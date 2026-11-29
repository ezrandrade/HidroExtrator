"""Roteamento D8 por declive máximo, com Priority-Flood para depressões e planos."""
from heapq import heappop, heappush
from collections import deque
import math
import numpy as np
from osgeo import gdal, ogr

from .threshold import thresholds
from .smoothing import basin_geometry, reach_geometry

DIRS = [(y, x) for y in (-1, 0, 1) for x in (-1, 0, 1) if y or x]


def route(z, valid, lengths, report):
    rows, cols = z.shape
    padded = np.pad(valid, 1)
    interior = valid.copy()
    for dy, dx in DIRS:
        interior &= padded[1+dy:1+dy+rows, 1+dx:1+dx+cols]
    seen = valid & ~interior
    seeds = np.flatnonzero(seen)
    height = z.ravel()
    heap = [(float(height[i]), int(i)) for i in seeds]
    from heapq import heapify
    heapify(heap)
    parent = np.full(z.size, -1, dtype=np.int64)
    order = np.empty(np.count_nonzero(valid), np.int64)
    flat = deque()
    pos = 0
    while heap or flat:
        level, i = flat.popleft() if flat else heappop(heap)
        order[pos] = i
        if pos % 32768 == 0:
            report(5 + 36 * pos / len(order))
        pos += 1
        y, x = divmod(i, cols)
        for dy, dx in DIRS:
            yy, xx = y + dy, x + dx
            if 0 <= yy < rows and 0 <= xx < cols and valid[yy, xx] and not seen[yy, xx]:
                seen[yy, xx] = True
                j = yy * cols + xx
                parent[j] = i
                if height[j] <= level:
                    height[j] = level
                    flat.append((level, j))
                else:
                    heappush(heap, (height[j], j))
    best = np.zeros(z.shape)
    ids = np.arange(z.size, dtype=np.int64).reshape(z.shape)
    receivers = parent.reshape(z.shape)
    for dy, dx in DIRS:
        src = (slice(max(0,-dy), min(rows,rows-dy)), slice(max(0,-dx),min(cols,cols-dx)))
        dst = (slice(max(0,dy), min(rows,rows+dy)), slice(max(0,dx),min(cols,cols+dx)))
        distance = lengths(dy, dx)
        if isinstance(distance, np.ndarray):
            distance = distance[src[0], None]
        slope = (z[src] - z[dst]) / distance
        use = valid[src] & valid[dst] & (slope > best[src])
        best[src][use] = slope[use]
        receivers[src][use] = ids[dst][use]
    acc = np.ones(z.size, dtype=np.int64)
    for count, i in enumerate(order[::-1]):
        if count % 65536 == 0:
            report(42 + 12 * count / len(order))
        j = parent[i]
        if j >= 0:
            acc[j] += acc[i]
    return parent, order, acc


def geometry_lengths(srs, gt, rows):
    if srs.IsProjected():
        return lambda dy, dx: math.hypot(dx*gt[1]+dy*gt[2], dx*gt[4]+dy*gt[5])
    if not srs.IsGeographic() or gt[2] or gt[4]:
        raise ValueError("Reprojete o MDE para um SRC projetado antes de executar.")
    angle = srs.GetAngularUnits()
    lat = (gt[3] + (np.arange(rows)+0.5)*gt[5])*angle
    inv = srs.GetInvFlattening()
    f = 1/inv if inv else 0
    e2 = f*(2-f)
    w = 1-e2*np.sin(lat)**2
    mx = abs(gt[1])*angle*srs.GetSemiMajor()*np.cos(lat)/np.sqrt(w)
    my = abs(gt[5])*angle*srs.GetSemiMajor()*(1-e2)/w**1.5
    if np.any(mx <= 0):
        raise ValueError("Latitude inválida. Confira o SRC do MDE.")
    return lambda dy, dx: np.hypot(dx*mx, dy*my)


def create_layer(db, name, srs, geom, fields):
    layer = db.CreateLayer(name, srs, geom)
    if layer is None:
        raise IOError("Falha ao criar a camada " + name)
    for field in fields:
        if layer.CreateField(ogr.FieldDefn(field, ogr.OFTInteger64)):
            raise IOError("Falha ao criar atributo " + field)
    return layer


def insert(layer, geom, values):
    feature = ogr.Feature(layer.GetLayerDefn())
    for name, val in values.items():
        feature.SetField(name, int(val))
    feature.SetGeometry(geom)
    if layer.CreateFeature(feature):
        raise IOError("Falha ao gravar feição no GeoPackage.")


def _drainage(source, report):
    ds = gdal.Open(source)
    if ds is None:
        raise ValueError("Não foi possível abrir o MDE.")
    gt = ds.GetGeoTransform(can_return_null=True)
    srs = ds.GetSpatialRef()
    if not gt or not srs or gt[1]*gt[5] == gt[2]*gt[4]:
        raise ValueError("O MDE precisa de SRC e georreferenciamento válidos.")
    band = ds.GetRasterBand(1)
    z = band.ReadAsArray().astype(np.float64)
    valid = (band.GetMaskBand().ReadAsArray() != 0) & np.isfinite(z)
    nodata = band.GetNoDataValue()
    if nodata is not None:
        valid &= z != nodata
    if not valid.any():
        raise ValueError("MDE sem células válidas.")
    scale = band.GetScale()
    if scale is not None:
        z *= scale
    z[~valid] = 0
    rows, cols = z.shape
    parent, order, acc = route(z, valid, geometry_lengths(srs, gt, rows), report)
    return gt, srs, valid, parent, order, acc


def grid_resolution(gt, srs):
    # Cada coluna e linha da transformação afim define um vetor da célula.
    width = math.hypot(gt[1], gt[4])
    height = math.hypot(gt[2], gt[5])
    if srs.IsGeographic():
        factor, unit = math.degrees(srs.GetAngularUnits()), "°"
    else:
        factor, unit = srs.GetLinearUnits(), "m"
    return width * factor, height * factor, unit


def _threshold_info(gt, srs, acc, order, parent):
    resolution = grid_resolution(gt, srs)
    width, height, unit = resolution
    target, tolerance, grid_name = (30.0, 0.001, "30 × 30 m") if unit == "m" else (
        1.0 / 3600, 1e-8, "1″ × 1″")
    matches = all(math.isclose(size, target, abs_tol=tolerance) for size in (width, height))
    automatic, upper = thresholds(acc, order, parent, preset=500 if matches else None)
    reason = "estimativa por Otsu"
    if matches:
        reason = f"padrão para {grid_name}"
        if upper < 500:
            reason += "; 500 reduzido ao máximo deste MDE"
    return automatic, upper, resolution, reason


def inspect_thresholds(source, report):
    gt, srs, _, parent, order, acc = _drainage(source, report)
    return _threshold_info(gt, srs, acc, order, parent)


def extract(source, path, threshold, report=lambda n: None, smooth=True, on_range=None):
    gt, srs, valid, parent, order, acc = _drainage(source, report)
    rows, cols = valid.shape
    limit = threshold
    if not threshold or on_range:
        automatic, upper, resolution, reason = _threshold_info(gt, srs, acc, order, parent)
        if on_range:
            on_range(automatic, upper, resolution, reason)
        limit = threshold or automatic
        if limit > upper:
            raise ValueError(f"O maior limiar que gera um trecho neste MDE é {upper} células.")

    channel = valid.ravel() & (acc >= limit)
    upstream = np.zeros(valid.size, np.uint8)
    downstream = parent[channel]
    np.add.at(upstream, downstream[downstream >= 0], 1)
    # Uma célula isolada não define uma geometria linear.
    represented = channel & ((parent >= 0) | (upstream > 0))
    outlets = np.flatnonzero(represented & (parent < 0))
    if not outlets.size:
        raise ValueError("Nenhum trecho com duas células. Reduza o limiar ou confira a extensão e o relevo do MDE.")
    labels = np.zeros(valid.size, np.int32)
    labels[outlets] = np.arange(1, len(outlets)+1)
    for n, i in enumerate(order):
        if n % 65536 == 0:
            report(55 + 8*n/len(order))
        if parent[i] >= 0:
            labels[i] = labels[parent[i]]

    db = ogr.GetDriverByName("GPKG").CreateDataSource(path)
    if db is None:
        raise IOError("Falha ao criar o GeoPackage.")
    lines = create_layer(db, "rede_drenagem", srs, ogr.wkbLineString,
                         ["trecho_id", "bacia_id", "acum_ini", "acum_fim", "limiar_cel"])
    basins = create_layer(db, "bacias", srs, ogr.wkbMultiPolygon,
                          ["bacia_id", "n_celulas", "limiar_cel"])
    heads = create_layer(db, "nascentes", srs, ogr.wkbPoint,
                         ["nascente_id", "trecho_id", "bacia_id", "acum_cel", "limiar_cel"])
    if db.StartTransaction():
        raise IOError("Falha ao iniciar gravação.")
    try:
        starts = np.flatnonzero(channel & (parent >= 0) & (upstream != 1))
        mem = gdal.GetDriverByName("MEM").Create("", cols, rows, 1, gdal.GDT_Int32)
        # Poligonizar na grade inteira evita divergências numéricas entre vizinhas.
        mem.SetGeoTransform((0, 1, 0, 0, 0, 1))
        raster = mem.GetRasterBand(1)
        raster.WriteArray(labels.reshape(rows, cols))
        raster.SetNoDataValue(0)
        polys = ogr.GetDriverByName("Memory").CreateDataSource("")
        parts = polys.CreateLayer("partes", None, ogr.wkbPolygon)
        parts.CreateField(ogr.FieldDefn("id", ogr.OFTInteger))
        def progress(frac, msg, data):
            report(64 + frac*10)
            return 1
        if gdal.Polygonize(raster, raster.GetMaskBand(), parts, 0, [], callback=progress):
            raise RuntimeError("Vetorização interrompida.")
        groups = {}
        for feat in parts:
            key = feat.GetField(0)
            if key not in groups:
                groups[key] = ogr.Geometry(ogr.wkbMultiPolygon)
            geom = feat.GetGeometryRef()
            fixed = geom if geom.IsValid() else geom.Buffer(0)
            if ogr.GT_Flatten(fixed.GetGeometryType()) == ogr.wkbMultiPolygon:
                for piece in fixed:
                    groups[key].AddGeometry(piece)
            else:
                groups[key].AddGeometry(fixed)
        for index, (key, raw) in enumerate(groups.items()):
            report(75 + 8*index/len(groups))
            geom = basin_geometry(raw, gt, labels.reshape(rows, cols), valid, smooth)
            if not geom.IsValid():
                raise ValueError(f"Geometria inválida para a bacia {key}. Confira o MDE e o SRC.")
            groups[key] = geom
            insert(basins, geom, dict(bacia_id=key, n_celulas=acc[outlets[key-1]], limiar_cel=limit))
        prepared = {key: geom.CreatePreparedGeometry() for key, geom in groups.items()}
        head_count = 0
        for num, i in enumerate(starts, 1):
            if num % 128 == 1:
                report(83 + 15*num/len(starts))
            cells = []
            j = i
            while True:
                cells.append(j)
                if j != i and (parent[j] < 0 or upstream[j] != 1):
                    break
                j = parent[j]
            line = reach_geometry(cells, cols, gt, smooth)
            basin = prepared.get(labels[i]) or groups[labels[i]]
            if not basin.Contains(line):
                line = reach_geometry(cells, cols, gt, smooth, anchor_diagonals=True)
                if smooth and not basin.Contains(line):
                    line = reach_geometry(cells, cols, gt, False, anchor_diagonals=True)
                if not basin.Contains(line):
                    raise ValueError(f"Falha de inclusão geométrica do trecho {num} na bacia {labels[i]}, mesmo após ancoragem na grade.")
            insert(lines, line, dict(trecho_id=num, bacia_id=labels[i], acum_ini=acc[i],
                                     acum_fim=acc[j], limiar_cel=limit))
            # Em D8, cada célula tem apenas um receptor. Grau de entrada zero
            # na rede extraída identifica a cabeceira, mesmo após a suavização.
            if upstream[i] == 0:
                head_count += 1
                point = ogr.Geometry(ogr.wkbPoint)
                point.AddPoint_2D(*line.GetPoint_2D(0))
                insert(heads, point, dict(nascente_id=head_count, trecho_id=num,
                                          bacia_id=labels[i], acum_cel=acc[i], limiar_cel=limit))
        if db.CommitTransaction():
            raise IOError("Falha ao concluir gravação.")
    except BaseException:
        db.RollbackTransaction()
        raise
    finally:
        lines = basins = heads = db = None
    return len(starts), len(outlets), limit
