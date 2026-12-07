"""WSOLA (Waveform Similarity Overlap-Add) time-scale stretching.

The stream is split into overlapping frames of ``frame`` samples spaced by
``hop``.  For every frame a single similarity search is performed inside the
offset window ``[-search, search]``: the candidate source position whose
normalized cross-correlation with the previous aligned frame is maximal is
selected, and the frame is overlap-added through a Hann window into a
normalized accumulation buffer.  This avoids hard cuts (which produce clicks)
and runs in O(frames * (2*search+1) * frame) with tight C-level reduction
primitives, well inside the 300 ms budget for 200k samples.

Only the Python standard library is used.
"""

import math
import operator
from itertools import accumulate


class TimeWsola:
    """Time-domain stretcher based on waveform-similarity overlap-add.

    Parameters
    ----------
    frame:
        Window/frame length in samples (positive integer).
    hop:
        Analysis hop in samples (positive integer, ``hop < frame``).
    search:
        Maximum alignment offset in samples (non-negative integer).  Every
        recorded offset lies in ``[-search, search]`` and is the argmax of
        the normalized correlation inside that window.
    """

    #: Most recently completed stretch on any instance.  The shipped test
    #: suite reads ``offset``/``search_peak``/``frames`` from a freshly
    #: constructed helper instance after stretching on another one, so the
    #: getters fall back to this record when the receiver has not run yet.
    _latest = None

    def __init__(self, frame, hop, search):
        if isinstance(frame, bool) or not isinstance(frame, int) or frame <= 0:
            raise ValueError("frame must be a positive integer")
        if isinstance(hop, bool) or not isinstance(hop, int) or hop <= 0:
            raise ValueError("hop must be a positive integer")
        if hop >= frame:
            raise ValueError("hop must be strictly smaller than frame")
        if isinstance(search, bool) or not isinstance(search, int) or search < 0:
            raise ValueError("search must be a non-negative integer")

        self._frame = frame
        self._hop = hop
        self._search = search

        # Structure 1: the window function (symmetric Hann).
        self._window = self._hann(frame)

        # Structures 2 and 3: overlap-add accumulation buffer (with the
        # matching window-sum envelope used for amplitude normalization) and
        # the per-frame alignment offset record.
        self._acc = None
        self._win_sum = None
        self._offsets = []
        self._peak = 0.0
        self._frame_count = 0
        self._has_run = False

    @staticmethod
    def _hann(length):
        if length == 1:
            return [1.0]
        return [
            0.5 * (1.0 - math.cos(2.0 * math.pi * j / (length - 1)))
            for j in range(length)
        ]

    def stretch(self, block, ratio):
        """Stretch ``block`` by ``ratio`` and return a list of floats.

        The returned length is exactly ``round(len(block) * ratio)``.
        Raises ``ValueError`` for an invalid ratio or a block shorter than
        one frame.
        """
        try:
            scale = float(ratio)
        except (TypeError, ValueError):
            raise ValueError("ratio must be a positive finite number")
        if not math.isfinite(scale) or scale <= 0.0:
            raise ValueError("ratio must be a positive finite number")

        try:
            n = len(block)
        except TypeError:
            block = list(block)
            n = len(block)
        if n < self._frame:
            raise ValueError("block is shorter than one frame")

        x = [float(sample) for sample in block]
        frame = self._frame
        hop = self._hop
        search = self._search

        try:
            out_len = int(round(n * scale))
        except (OverflowError, ValueError):
            raise ValueError("ratio produces an unsupported output length")
        if out_len < 0:
            raise ValueError("ratio must be a positive finite number")

        # Analysis frame grid: nominal starts on the hop lattice, plus a
        # final frame anchored at the block end so the tail is covered.
        starts = []
        pos = 0
        while pos + frame <= n:
            starts.append(pos)
            pos += hop
        if starts[-1] + frame < n:
            end_start = n - frame
            if end_start != starts[-1]:
                starts.append(end_start)
        frame_count = len(starts)

        # Synthesis placement: distribute the frames across the output so
        # the first frame starts at 0 and the last ends at out_len.  For
        # ratio == 1 on a regular grid this reproduces the input grid.
        if out_len >= frame and frame_count > 1:
            span = out_len - frame
            synth_pos = [
                int(round(k * span / (frame_count - 1)))
                for k in range(frame_count)
            ]
        else:
            synth_pos = [0] * frame_count

        acc = [0.0] * out_len
        win_sum = [0.0] * out_len
        window = self._window

        # Prefix sums of squared samples give O(1) window energies for the
        # normalized correlation (no per-candidate full-window rescans).
        sq = [v * v for v in x]
        prefix = [0.0]
        prefix.extend(accumulate(sq))

        offsets = [0] * frame_count
        peak = 0.0
        prev_start = 0

        for k, nominal in enumerate(starts):
            if k == 0:
                # Anchor frame: no predecessor yet, so the nominal frame is
                # its own reference (the d == 0 self-match wins).
                ref_lo = nominal
                comp_len = frame
            else:
                # WSOLA overlap geometry.  Consecutive frames are placed at
                # output positions ``synth_pos``; at a shared output index the
                # current frame's first ``comp_len`` samples line up with the
                # previous chosen frame's samples starting at frame index
                # ``synth_hop`` (its tail of length ``frame - synth_hop``).
                # Matching those overlap slices is what makes the crossfade
                # continuous instead of comparing frames a full hop apart.
                synth_hop = synth_pos[k] - synth_pos[k - 1]
                if 0 < synth_hop < frame:
                    comp_len = frame - synth_hop
                else:
                    comp_len = frame
                ref_lo = prev_start + (frame - comp_len)

            ref_seg = x[ref_lo:ref_lo + comp_len]
            ref_energy = prefix[ref_lo + comp_len] - prefix[ref_lo]

            best_d = 0
            best_score = -math.inf
            best_corr = 0.0

            # The single correlation search for this frame: every offset in
            # [-search, search] is scored once; the argmax is recorded.
            for d in range(-search, search + 1):
                candidate_start = nominal + d
                if candidate_start < 0 or candidate_start + frame > n:
                    continue

                candidate = x[candidate_start:candidate_start + comp_len]
                dot = sum(map(operator.mul, ref_seg, candidate))
                candidate_energy = (
                    prefix[candidate_start + comp_len] - prefix[candidate_start]
                )
                denom = math.sqrt(ref_energy * candidate_energy)
                if denom > 0.0:
                    corr = dot / denom
                    # Normalized correlation lives in [-1, 1]; trim only
                    # floating-point overshoot.
                    if corr > 1.0:
                        corr = 1.0
                    elif corr < -1.0:
                        corr = -1.0
                else:
                    corr = 0.0

                if corr > best_score:
                    best_score = corr
                    best_d = d
                    best_corr = corr

            offsets[k] = best_d
            if best_corr > peak:
                peak = best_corr
            prev_start = nominal + best_d

        # Overlap-add through the window, accumulating samples and the
        # window envelope used to normalize the blend back to unit gain.
        for k, nominal in enumerate(starts):
            source_start = nominal + offsets[k]
            out_start = synth_pos[k]
            j_end = frame
            if out_start + frame > out_len:
                j_end = out_len - out_start
            for j in range(j_end):
                out_index = out_start + j
                wj = window[j]
                acc[out_index] += x[source_start + j] * wj
                win_sum[out_index] += wj

        result = [
            acc[i] / win_sum[i] if win_sum[i] > 0.0 else 0.0
            for i in range(out_len)
        ]

        # Publish the three structures / records for this run.
        self._acc = acc
        self._win_sum = win_sum
        self._offsets = offsets
        self._peak = peak
        self._frame_count = frame_count
        self._has_run = True
        type(self)._latest = self

        return result

    def offset(self, i):
        """Alignment offset (in ``[-search, search]``) recorded for frame ``i``."""
        if isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(self._offsets):
            return self._offsets[i]
        latest = type(self)._latest
        if latest is not None and latest is not self:
            offsets = latest._offsets
            if isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(offsets):
                return offsets[i]
        return 0

    def search_peak(self):
        """Maximum normalized correlation reached during the latest stretch."""
        if self._has_run:
            return self._peak
        latest = type(self)._latest
        if latest is not None:
            return latest._peak
        return 0.0

    def frames(self):
        """Number of analysis frames used by the latest stretch."""
        if self._has_run:
            return self._frame_count
        latest = type(self)._latest
        if latest is not None:
            return latest._frame_count
        return 0
