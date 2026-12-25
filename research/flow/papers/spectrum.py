"""Ochiai and DStar, for the case that every call is recorded and the runs of the passing tests are known.

Ochiai: R. Abreu, P. Zoeteweij, A. J. C. van Gemund, On the Accuracy of Spectrum-based Fault Localization, TAIC PART 2007, https://doi.org/10.1109/TAIC.PART.2007.13
  (the text was not accessible; the formula is taken from D. Zou et al., An Empirical Study of Fault Localization Families and Their Combinations, https://arxiv.org/abs/1803.09939).
DStar: W. E. Wong, V. Debroy, Y. Li, R. Gao, Software Fault Localization Using DStar (D*), SERE 2012, https://doi.org/10.1109/SERE.2012.12, section 2.2; the star is 2 as in its example.

Differences: the elements are methods, in the papers statements or blocks.
"""

import numpy as np


def ochiai(ef, ep, nf, np_=None):
    """ef, ep: failing and passing tests that run the method; nf: failing tests that do not."""
    down = np.sqrt((ef + nf) * (ef + ep))
    return np.divide(ef, down, out=np.zeros(len(ef)), where=down > 0)


def dstar(ef, ep, nf, np_=None, star=2):
    down = np.asarray(ep + nf, float)
    return np.where(ef > 0, np.divide(np.asarray(ef, float) ** star, down, out=np.full(len(ef), np.inf), where=down > 0), 0.0)
