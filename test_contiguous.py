import numpy as np
data = np.ones(10, dtype=np.int16)
c = np.column_stack((data, data))
print("C-contiguous:", c.flags.c_contiguous)
print("F-contiguous:", c.flags.f_contiguous)

d = np.zeros(20, dtype=np.int16)
d[0::2] = data
d[1::2] = data
print("Manual interleave C-contig:", d.flags.c_contiguous)
