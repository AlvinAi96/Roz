"""用机器人的固定零件网格判断顶点是否在零件内部。"""

import numpy as np
from scipy.spatial import ConvexHull


class LinkMesh:
    """输入封闭且面朝向一致的三角网格。只查给定的点，不推断整条路径。"""

    def __init__(self, vertices, faces):
        self.vertices = np.asarray(vertices, dtype=float)
        self.triangles = self.vertices[faces]
        self.low = self.vertices.min(axis=0)
        self.high = self.vertices.max(axis=0)
        self.planes = ConvexHull(self.vertices).equations

    def contains_any(self, points):
        # 先排除包围盒和凸包外的点。凸包内部仍可能是两个零件之间的空隙。
        points = points[((points > self.low) & (points < self.high)).all(axis=1)]
        depth = (points @ self.planes[:, :3].T + self.planes[:, 3]).max(axis=1)
        for index in np.argsort(depth):
            if depth[index] >= 0:
                break
            if self._inside(points[index]):
                return True
        return False

    def _inside(self, point):
        # 从该点看所有三角面。带符号立体角之和在外部为 0，内部为 ±4π。
        rays = self.triangles - point
        lengths = np.linalg.norm(rays, axis=2)
        if not lengths.all():
            return False
        a, b, c = (rays / lengths[:, :, None]).transpose(1, 0, 2)
        numerator = np.einsum("ij,ij->i", a, np.cross(b, c))
        denominator = 1 + np.einsum("ij,ij->i", a + b, c) + np.einsum("ij,ij->i", a, b)
        half_angles = np.arctan2(numerator, denominator)
        return abs(half_angles.sum()) > np.pi
