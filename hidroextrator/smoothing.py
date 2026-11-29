"""Suavização local em coordenadas de grade, antes da transformação afim."""
from math import copysign
from osgeo import ogr, gdal


def add_point(geom, gt, point):
    geom.AddPoint_2D(*gdal.ApplyGeoTransform(gt, *point))


def rounded_divider(vertex, previous, following, grid, valid):
    """As duas faces consultam os mesmos quatro rótulos e os mesmos braços."""
    x, y = map(int, vertex)
    rows, cols = grid.shape
    if not (0 < x < cols and 0 < y < rows):
        return (vertex,)
    if not valid[y-1:y+1, x-1:x+1].all():
        return (vertex,)
    quadrants = grid[y-1:y+1, x-1:x+1].ravel().tolist()
    # Apenas cantos simples 3:1. Encontros triplos e contatos diagonais ficam fixos.
    if len(set(quadrants)) != 2 or quadrants.count(quadrants[0]) == 2:
        return (vertex,)

    def towards(neighbor):
        return tuple(v + copysign(0.25, n-v) if n != v else v
                     for v, n in zip(vertex, neighbor))
    return towards(previous), towards(following)


def basin_geometry(parts, gt, grid, valid, smooth):
    multi = ogr.Geometry(ogr.wkbMultiPolygon)
    for part in parts:
        polygon = ogr.Geometry(ogr.wkbPolygon)
        for raw_ring in part:
            ring = ogr.Geometry(ogr.wkbLinearRing)
            points = raw_ring.GetPoints()
            corners = [tuple(p[:2]) for p in points[:-1]]
            for i, vertex in enumerate(corners):
                rounded = (vertex,)
                if smooth:
                    rounded = rounded_divider(vertex, corners[i-1], corners[(i+1) % len(corners)], grid, valid)
                for point in rounded:
                    add_point(ring, gt, point)
            ring.CloseRings()
            polygon.AddGeometry(ring)
        multi.AddGeometry(polygon)
    return multi


def reach_geometry(cells, cols, gt, smooth, anchor_diagonals=False):
    """Mantém nós e a metade central de cada aresta D8, inclusive cruzamentos."""
    points = []
    for cell in cells:
        y, x = divmod(int(cell), cols)
        points.append((x+0.5, y+0.5))
    line = ogr.Geometry(ogr.wkbLineString)
    add_point(line, gt, points[0])
    for index, (before, vertex) in enumerate(zip(points, points[1:]), 1):
        if anchor_diagonals and before[0] != vertex[0] and before[1] != vertex[1]:
            # Mesmo canto inteiro e mesma transformação usados em basin_geometry.
            # A interpolação direta em coordenadas do SRC pode passar ao lado.
            corner = ((before[0] + vertex[0])/2, (before[1] + vertex[1])/2)
            add_point(line, gt, corner)
        if index == len(points)-1:
            add_point(line, gt, vertex)
            break
        after = points[index+1]
        if smooth and (before[0]+after[0], before[1]+after[1]) != (2*vertex[0], 2*vertex[1]):
            for neighbor in (before, after):
                add_point(line, gt, tuple(v+(n-v)*0.25 for v, n in zip(vertex, neighbor)))
        else:
            add_point(line, gt, vertex)
    return line
