// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================

package com.pathfindergod.spoke.ui.pit

import com.pathfindergod.spoke.ui.dice.Die
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt

data class DieMesh(
    val positions: FloatArray,
    val uvs: FloatArray,
    val tangents: FloatArray,
    val indices: ShortArray,
    val faceNumbers: IntArray,
    val faceKinds: IntArray,
    val facePoints: List<List<FloatArray>>,
    val faceUvs: List<List<FloatArray>>,
    val faceUps: List<FloatArray>,
    val centroidNormals: FloatArray,
    val cols: Int,
    val rows: Int,
) {
    val faceCount: Int get() = faceNumbers.size

    fun centroidNormal(face: Int): FloatArray = floatArrayOf(
        centroidNormals[face * 3],
        centroidNormals[face * 3 + 1],
        centroidNormals[face * 3 + 2],
    )

    fun planeNormal(face: Int): FloatArray {
        val corners = facePoints[face]
        val u = floatArrayOf(
            corners[1][0] - corners[0][0],
            corners[1][1] - corners[0][1],
            corners[1][2] - corners[0][2],
        )
        val v = floatArrayOf(
            corners[2][0] - corners[0][0],
            corners[2][1] - corners[0][1],
            corners[2][2] - corners[0][2],
        )
        val n = floatArrayOf(
            u[1] * v[2] - u[2] * v[1],
            u[2] * v[0] - u[0] * v[2],
            u[0] * v[1] - u[1] * v[0],
        )
        val length = sqrt((n[0] * n[0] + n[1] * n[1] + n[2] * n[2]).toDouble()).toFloat()
        return floatArrayOf(n[0] / length, n[1] / length, n[2] / length)
    }

    fun faceIndexOf(value: Int): Int = faceNumbers.indexOf(value)

    fun centroidNormalFor(value: Int): FloatArray? {
        val index = faceIndexOf(value)
        return if (index < 0) null else centroidNormal(index)
    }
}

object DieMeshBuilder {
    const val TRI = 0
    const val QUAD = 1
    const val PENT = 2

    const val TRAPEZO_RING_NUMERATOR = 0.22451399f
    const val TRAPEZO_RING_DENOMINATOR = 2.12662702f

    private data class Poly(val verts: IntArray, val kind: Int)
    private data class Tri(val v: IntArray, val c: IntArray, val face: Int)
    private data class FaceFrame(val uvs: List<FloatArray>, val up: FloatArray)

    fun tileCorner(kind: Int, k: Int): Pair<Float, Float> {
        if (kind == QUAD) {
            return when (k) {
                0 -> 0.15f to 0.15f
                1 -> 0.85f to 0.15f
                2 -> 0.85f to 0.85f
                else -> 0.15f to 0.85f
            }
        }
        if (kind == PENT) {
            val angle = -Math.PI.toFloat() / 2f + k * 2f * Math.PI.toFloat() / 5f
            return (0.5f + 0.36f * cos(angle)) to (0.5f + 0.36f * sin(angle))
        }
        return when (k) {
            0 -> 0.5f to 0.15f
            1 -> 0.15f to 0.85f
            else -> 0.85f to 0.85f
        }
    }

    fun build(die: Die): DieMesh = when (die) {
        Die.D4 -> assemble(tetrahedron(), 1, null)
        Die.D6 -> assemble(cube(), 1, 7)
        Die.D8 -> assemble(octahedron(), 1, 9)
        Die.D10 -> assemble(trapezohedron(), 1, 11)
        Die.D12 -> assemble(dodecahedron(), 1, 13)
        Die.D20 -> assemble(icosahedron(), 1, 21)
    }

    private fun tetrahedron(): Pair<List<FloatArray>, List<Poly>> {
        val verts = listOf(
            floatArrayOf(1f, 1f, 1f),
            floatArrayOf(1f, -1f, -1f),
            floatArrayOf(-1f, 1f, -1f),
            floatArrayOf(-1f, -1f, 1f),
        )
        val polys = listOf(
            Poly(intArrayOf(1, 2, 3), TRI),
            Poly(intArrayOf(0, 2, 3), TRI),
            Poly(intArrayOf(0, 1, 3), TRI),
            Poly(intArrayOf(0, 1, 2), TRI),
        )
        return verts to polys
    }

    private fun cube(): Pair<List<FloatArray>, List<Poly>> {
        val verts = listOf(
            floatArrayOf(1f, 1f, 1f),
            floatArrayOf(1f, -1f, 1f),
            floatArrayOf(1f, -1f, -1f),
            floatArrayOf(1f, 1f, -1f),
            floatArrayOf(-1f, 1f, 1f),
            floatArrayOf(-1f, 1f, -1f),
            floatArrayOf(-1f, -1f, -1f),
            floatArrayOf(-1f, -1f, 1f),
            floatArrayOf(1f, 1f, 1f),
            floatArrayOf(1f, 1f, -1f),
            floatArrayOf(-1f, 1f, -1f),
            floatArrayOf(-1f, 1f, 1f),
            floatArrayOf(1f, -1f, 1f),
            floatArrayOf(-1f, -1f, 1f),
            floatArrayOf(-1f, -1f, -1f),
            floatArrayOf(1f, -1f, -1f),
            floatArrayOf(1f, 1f, 1f),
            floatArrayOf(1f, -1f, 1f),
            floatArrayOf(-1f, -1f, 1f),
            floatArrayOf(-1f, 1f, 1f),
            floatArrayOf(1f, 1f, -1f),
            floatArrayOf(-1f, 1f, -1f),
            floatArrayOf(-1f, -1f, -1f),
            floatArrayOf(1f, -1f, -1f),
        )
        val polys = listOf(
            Poly(intArrayOf(0, 1, 2, 3), QUAD),
            Poly(intArrayOf(4, 5, 6, 7), QUAD),
            Poly(intArrayOf(8, 9, 10, 11), QUAD),
            Poly(intArrayOf(12, 13, 14, 15), QUAD),
            Poly(intArrayOf(16, 17, 18, 19), QUAD),
            Poly(intArrayOf(20, 21, 22, 23), QUAD),
        )
        return verts to polys
    }

    private fun octahedron(): Pair<List<FloatArray>, List<Poly>> {
        val verts = listOf(
            floatArrayOf(0f, 0f, 1f),
            floatArrayOf(0f, 0f, -1f),
            floatArrayOf(1f, 0f, 0f),
            floatArrayOf(0f, 1f, 0f),
            floatArrayOf(-1f, 0f, 0f),
            floatArrayOf(0f, -1f, 0f),
        )
        val polys = listOf(
            Poly(intArrayOf(0, 2, 3), TRI),
            Poly(intArrayOf(0, 3, 4), TRI),
            Poly(intArrayOf(0, 4, 5), TRI),
            Poly(intArrayOf(0, 5, 2), TRI),
            Poly(intArrayOf(1, 3, 2), TRI),
            Poly(intArrayOf(1, 4, 3), TRI),
            Poly(intArrayOf(1, 5, 4), TRI),
            Poly(intArrayOf(1, 2, 5), TRI),
        )
        return verts to polys
    }

    private fun trapezohedron(): Pair<List<FloatArray>, List<Poly>> {
        val apexH = 1.134f
        val ringH = apexH * TRAPEZO_RING_NUMERATOR / TRAPEZO_RING_DENOMINATOR
        val verts = mutableListOf(
            floatArrayOf(0f, apexH, 0f),
            floatArrayOf(0f, -apexH, 0f),
        )
        for (i in 0 until 10) {
            val angle = i * Math.PI.toFloat() / 5f
            val y = if (i % 2 == 0) ringH else -ringH
            verts.add(floatArrayOf(cos(angle), y, sin(angle)))
        }
        fun ring(i: Int): Int = 2 + ((i % 10) + 10) % 10
        val polys = mutableListOf<Poly>()
        for (i in 0 until 5) {
            polys.add(
                Poly(
                    intArrayOf(0, ring(2 * i), ring(2 * i + 1), ring(2 * i + 2)),
                    QUAD,
                ),
            )
        }
        for (i in 0 until 5) {
            polys.add(
                Poly(
                    intArrayOf(1, ring(2 * i + 1), ring(2 * i), ring(2 * i - 1)),
                    QUAD,
                ),
            )
        }
        return verts to polys
    }

    private fun dodecahedron(): Pair<List<FloatArray>, List<Poly>> {
        val ratio = ((1.0 + sqrt(5.0)) / 2.0).toFloat()
        val ico = listOf(
            floatArrayOf(-1f, ratio, 0f),
            floatArrayOf(1f, ratio, 0f),
            floatArrayOf(-1f, -ratio, 0f),
            floatArrayOf(1f, -ratio, 0f),
            floatArrayOf(0f, -1f, ratio),
            floatArrayOf(0f, 1f, ratio),
            floatArrayOf(0f, -1f, -ratio),
            floatArrayOf(0f, 1f, -ratio),
            floatArrayOf(ratio, 0f, -1f),
            floatArrayOf(ratio, 0f, 1f),
            floatArrayOf(-ratio, 0f, -1f),
            floatArrayOf(-ratio, 0f, 1f),
        )
        val icoFaces = listOf(
            intArrayOf(0, 11, 5),
            intArrayOf(0, 5, 1),
            intArrayOf(0, 1, 7),
            intArrayOf(0, 7, 10),
            intArrayOf(0, 10, 11),
            intArrayOf(1, 5, 9),
            intArrayOf(5, 11, 4),
            intArrayOf(11, 10, 2),
            intArrayOf(10, 7, 6),
            intArrayOf(7, 1, 8),
            intArrayOf(3, 9, 4),
            intArrayOf(3, 4, 2),
            intArrayOf(3, 2, 6),
            intArrayOf(3, 6, 8),
            intArrayOf(3, 8, 9),
            intArrayOf(4, 9, 5),
            intArrayOf(2, 4, 11),
            intArrayOf(6, 2, 10),
            intArrayOf(8, 6, 7),
            intArrayOf(9, 8, 1),
        )
        val centroids = icoFaces.map { f ->
            floatArrayOf(
                (ico[f[0]][0] + ico[f[1]][0] + ico[f[2]][0]) / 3f,
                (ico[f[0]][1] + ico[f[1]][1] + ico[f[2]][1]) / 3f,
                (ico[f[0]][2] + ico[f[1]][2] + ico[f[2]][2]) / 3f,
            )
        }
        val polys = mutableListOf<Poly>()
        for (m in ico.indices) {
            val n = norm(ico[m])
            val ref = if (kotlin.math.abs(n[1]) < 0.9f) {
                floatArrayOf(0f, 1f, 0f)
            } else {
                floatArrayOf(1f, 0f, 0f)
            }
            val t1 = norm(cross(n, ref))
            val t2 = cross(n, t1)
            val adjacent = icoFaces.indices.filter { f -> m in icoFaces[f] }
            val ordered = adjacent.sortedBy { f ->
                val r = sub(centroids[f], scale(n, dot(centroids[f], n)))
                atan2(dot(r, t2), dot(r, t1))
            }
            polys.add(Poly(ordered.toIntArray(), PENT))
        }
        return centroids to polys
    }

    private fun icosahedron(): Pair<List<FloatArray>, List<Poly>> {
        val ratio = ((1.0 + sqrt(5.0)) / 2.0).toFloat()
        val verts = listOf(
            floatArrayOf(-1f, ratio, 0f),
            floatArrayOf(1f, ratio, 0f),
            floatArrayOf(-1f, -ratio, 0f),
            floatArrayOf(1f, -ratio, 0f),
            floatArrayOf(0f, -1f, ratio),
            floatArrayOf(0f, 1f, ratio),
            floatArrayOf(0f, -1f, -ratio),
            floatArrayOf(0f, 1f, -ratio),
            floatArrayOf(ratio, 0f, -1f),
            floatArrayOf(ratio, 0f, 1f),
            floatArrayOf(-ratio, 0f, -1f),
            floatArrayOf(-ratio, 0f, 1f),
        )
        val polys = listOf(
            Poly(intArrayOf(0, 11, 5), TRI),
            Poly(intArrayOf(0, 5, 1), TRI),
            Poly(intArrayOf(0, 1, 7), TRI),
            Poly(intArrayOf(0, 7, 10), TRI),
            Poly(intArrayOf(0, 10, 11), TRI),
            Poly(intArrayOf(1, 5, 9), TRI),
            Poly(intArrayOf(5, 11, 4), TRI),
            Poly(intArrayOf(11, 10, 2), TRI),
            Poly(intArrayOf(10, 7, 6), TRI),
            Poly(intArrayOf(7, 1, 8), TRI),
            Poly(intArrayOf(3, 9, 4), TRI),
            Poly(intArrayOf(3, 4, 2), TRI),
            Poly(intArrayOf(3, 2, 6), TRI),
            Poly(intArrayOf(3, 6, 8), TRI),
            Poly(intArrayOf(3, 8, 9), TRI),
            Poly(intArrayOf(4, 9, 5), TRI),
            Poly(intArrayOf(2, 4, 11), TRI),
            Poly(intArrayOf(6, 2, 10), TRI),
            Poly(intArrayOf(8, 6, 7), TRI),
            Poly(intArrayOf(9, 8, 1), TRI),
        )
        return verts to polys
    }

    private fun assemble(
        shape: Pair<List<FloatArray>, List<Poly>>,
        low: Int,
        pairSum: Int?,
    ): DieMesh {
        val (verts, rawPolys) = shape
        val maxLen = verts.maxOf { v ->
            sqrt((v[0] * v[0] + v[1] * v[1] + v[2] * v[2]).toDouble()).toFloat()
        }
        val unit = verts.map { v ->
            floatArrayOf(v[0] / maxLen, v[1] / maxLen, v[2] / maxLen)
        }
        val polys = rawPolys.map { poly ->
            val pts = poly.verts.map { unit[it] }
            val n = newellOf(pts)
            val c = centroidOf(pts)
            if (n[0] * c[0] + n[1] * c[1] + n[2] * c[2] < 0f) {
                Poly(poly.verts.reversedArray(), poly.kind)
            } else {
                poly
            }
        }
        val tris = mutableListOf<Tri>()
        polys.forEachIndexed { fi, poly ->
            val corners = when (poly.kind) {
                QUAD -> listOf(
                    Triple(poly.verts[0], poly.verts[1], poly.verts[2]) to
                        intArrayOf(0, 1, 2),
                    Triple(poly.verts[0], poly.verts[2], poly.verts[3]) to
                        intArrayOf(0, 2, 3),
                )
                PENT -> (0 until 3).map { k ->
                    val idx = intArrayOf(0, 1 + k, 2 + k)
                    Triple(poly.verts[idx[0]], poly.verts[idx[1]], poly.verts[idx[2]]) to idx
                }
                else -> listOf(
                    Triple(poly.verts[0], poly.verts[1], poly.verts[2]) to
                        intArrayOf(0, 1, 2),
                )
            }
            corners.forEach { (vv, cc) ->
                tris.add(Tri(intArrayOf(vv.first, vv.second, vv.third), cc, fi))
            }
        }
        tris.forEach { tri ->
            val a = unit[tri.v[0]]
            val b = unit[tri.v[1]]
            val c = unit[tri.v[2]]
            val n = faceNormal(a, b, c)
            val g = centroid(a, b, c)
            if (n[0] * g[0] + n[1] * g[1] + n[2] * g[2] < 0f) {
                val tv = tri.v[1]
                tri.v[1] = tri.v[2]
                tri.v[2] = tv
                val tc = tri.c[1]
                tri.c[1] = tri.c[2]
                tri.c[2] = tc
            }
        }
        val faceNormals = polys.indices.map { fi ->
            val tri = tris.first { it.face == fi }
            faceNormal(unit[tri.v[0]], unit[tri.v[1]], unit[tri.v[2]])
        }
        val numbers = IntArray(polys.size)
        if (pairSum == null) {
            for (i in numbers.indices) numbers[i] = low + i
        } else {
            val assigned = BooleanArray(polys.size)
            var next = low
            for (i in numbers.indices) {
                if (assigned[i]) continue
                val mate = numbers.indices.firstOrNull { k ->
                    k != i && !assigned[k] &&
                        dot(faceNormals[i], faceNormals[k]) < -0.999f
                }
                numbers[i] = next
                assigned[i] = true
                if (mate != null) {
                    numbers[mate] = pairSum - next
                    assigned[mate] = true
                }
                next++
            }
        }
        val frames = polys.map { poly -> projectFace(poly.verts.map { unit[it] }) }
        val faceUvs = frames.map { it.uvs }
        val faceUps = frames.map { it.up }
        val grid = DieAtlas.gridFor(polys.size)
        val positions = FloatArray(tris.size * 9)
        val uvs = FloatArray(tris.size * 6)
        val tangents = FloatArray(tris.size * 12)
        val indices = ShortArray(tris.size * 3) { it.toShort() }
        tris.forEachIndexed { ti, tri ->
            val col = tri.face % grid.cols
            val row = tri.face / grid.cols
            for (corner in 0 until 3) {
                val out = ti * 3 + corner
                val v = unit[tri.v[corner]]
                positions[out * 3] = v[0]
                positions[out * 3 + 1] = v[1]
                positions[out * 3 + 2] = v[2]
                val projectedCorner = faceUvs[tri.face][tri.c[corner]]
                val fx = projectedCorner[0]
                val fy = projectedCorner[1]
                uvs[out * 2] = (col + fx) / grid.cols
                uvs[out * 2 + 1] = (row + fy) / grid.rows
            }
            writeTangent(tri, ti, positions, uvs, tangents)
        }
        val points = polys.map { poly -> poly.verts.map { unit[it] } }
        val centroidNormals = FloatArray(polys.size * 3)
        points.forEachIndexed { index, corners ->
            val n = norm(centroidOf(corners))
            centroidNormals[index * 3] = n[0]
            centroidNormals[index * 3 + 1] = n[1]
            centroidNormals[index * 3 + 2] = n[2]
        }
        return DieMesh(
            positions = positions,
            uvs = uvs,
            tangents = tangents,
            indices = indices,
            faceNumbers = numbers,
            faceKinds = polys.map { it.kind }.toIntArray(),
            facePoints = points,
            faceUvs = faceUvs,
            faceUps = faceUps,
            centroidNormals = centroidNormals,
            cols = grid.cols,
            rows = grid.rows,
        )
    }

    private fun projectFace(corners: List<FloatArray>): FaceFrame {
        val center = centroidOf(corners)
        val n = norm(newellOf(corners))
        val seed = if (abs(n[1]) < 0.9f) {
            floatArrayOf(0f, 1f, 0f)
        } else {
            floatArrayOf(0f, 0f, 1f)
        }
        val vAxis = norm(sub(seed, scale(n, dot(seed, n))))
        val uAxis = norm(cross(vAxis, n))
        var maxU = 0f
        var maxV = 0f
        val projected = corners.map { point ->
            val offset = sub(point, center)
            val x = dot(offset, uAxis)
            val y = dot(offset, vAxis)
            maxU = maxOf(maxU, abs(x))
            maxV = maxOf(maxV, abs(y))
            floatArrayOf(x, y)
        }
        val span = 0.36f
        val factor = minOf(
            if (maxU > 1e-6f) span / maxU else Float.MAX_VALUE,
            if (maxV > 1e-6f) span / maxV else Float.MAX_VALUE,
        )
        return FaceFrame(
            projected.map { point ->
                floatArrayOf(0.5f + point[0] * factor, 0.5f - point[1] * factor)
            },
            vAxis,
        )
    }

    private fun writeTangent(
        tri: Tri,
        ti: Int,
        positions: FloatArray,
        uvs: FloatArray,
        tangents: FloatArray,
    ) {
        val base = ti * 3
        val p = Array(3) { i ->
            floatArrayOf(
                positions[(base + i) * 3],
                positions[(base + i) * 3 + 1],
                positions[(base + i) * 3 + 2],
            )
        }
        val t = Array(3) { i ->
            floatArrayOf(uvs[(base + i) * 2], uvs[(base + i) * 2 + 1])
        }
        val e1 = sub(p[1], p[0])
        val e2 = sub(p[2], p[0])
        val du1 = t[1][0] - t[0][0]
        val dv1 = t[1][1] - t[0][1]
        val du2 = t[2][0] - t[0][0]
        val dv2 = t[2][1] - t[0][1]
        val det = du1 * dv2 - du2 * dv1
        val n = faceNormal(p[0], p[1], p[2])
        val seed = if (kotlin.math.abs(n[0]) < 0.9f) {
            norm(cross(n, floatArrayOf(1f, 0f, 0f)))
        } else {
            norm(cross(n, floatArrayOf(0f, 1f, 0f)))
        }
        val raw = if (kotlin.math.abs(det) < 1e-12f) {
            seed
        } else {
            val r = 1f / det
            norm(
                floatArrayOf(
                    (e1[0] * dv2 - e2[0] * dv1) * r,
                    (e1[1] * dv2 - e2[1] * dv1) * r,
                    (e1[2] * dv2 - e2[2] * dv1) * r,
                ),
            )
        }
        val projected = sub(raw, scale(n, dot(raw, n)))
        val projectedLength = sqrt(
            (projected[0] * projected[0] + projected[1] * projected[1] +
                projected[2] * projected[2]).toDouble(),
        ).toFloat()
        val tangent = if (projectedLength < 1e-6f) seed else norm(projected)
        val bitangent = cross(n, tangent)
        val q = quaternionFromFrame(tangent, bitangent, n)
        for (corner in 0 until 3) {
            val slot = (base + corner) * 4
            tangents[slot] = q[0]
            tangents[slot + 1] = q[1]
            tangents[slot + 2] = q[2]
            tangents[slot + 3] = q[3]
        }
    }

    private fun quaternionFromFrame(t: FloatArray, b: FloatArray, n: FloatArray): FloatArray {
        val m00 = t[0]
        val m10 = t[1]
        val m20 = t[2]
        val m01 = b[0]
        val m11 = b[1]
        val m21 = b[2]
        val m02 = n[0]
        val m12 = n[1]
        val m22 = n[2]
        val trace = m00 + m11 + m22
        if (trace > 0f) {
            val s = sqrt(trace + 1f) * 2f
            return floatArrayOf((m21 - m12) / s, (m02 - m20) / s, (m10 - m01) / s, s * 0.25f)
        }
        if (m00 > m11 && m00 > m22) {
            val s = sqrt(1f + m00 - m11 - m22) * 2f
            return floatArrayOf(s * 0.25f, (m01 + m10) / s, (m02 + m20) / s, (m21 - m12) / s)
        }
        if (m11 > m22) {
            val s = sqrt(1f + m11 - m00 - m22) * 2f
            return floatArrayOf((m01 + m10) / s, s * 0.25f, (m12 + m21) / s, (m02 - m20) / s)
        }
        val s = sqrt(1f + m22 - m00 - m11) * 2f
        return floatArrayOf((m02 + m20) / s, (m12 + m21) / s, s * 0.25f, (m10 - m01) / s)
    }

    private fun faceNormal(a: FloatArray, b: FloatArray, c: FloatArray): FloatArray {
        val u = floatArrayOf(b[0] - a[0], b[1] - a[1], b[2] - a[2])
        val v = floatArrayOf(c[0] - a[0], c[1] - a[1], c[2] - a[2])
        val n = floatArrayOf(
            u[1] * v[2] - u[2] * v[1],
            u[2] * v[0] - u[0] * v[2],
            u[0] * v[1] - u[1] * v[0],
        )
        return norm(n)
    }

    private fun centroid(a: FloatArray, b: FloatArray, c: FloatArray): FloatArray =
        floatArrayOf(
            (a[0] + b[0] + c[0]) / 3f,
            (a[1] + b[1] + c[1]) / 3f,
            (a[2] + b[2] + c[2]) / 3f,
        )

    private fun newellOf(corners: List<FloatArray>): FloatArray {
        var nx = 0f
        var ny = 0f
        var nz = 0f
        for (i in corners.indices) {
            val a = corners[i]
            val b = corners[(i + 1) % corners.size]
            nx += (a[1] - b[1]) * (a[2] + b[2])
            ny += (a[2] - b[2]) * (a[0] + b[0])
            nz += (a[0] - b[0]) * (a[1] + b[1])
        }
        return norm(floatArrayOf(nx, ny, nz))
    }

    private fun centroidOf(corners: List<FloatArray>): FloatArray {
        var x = 0f
        var y = 0f
        var z = 0f
        corners.forEach { x += it[0]; y += it[1]; z += it[2] }
        val n = corners.size.toFloat()
        return floatArrayOf(x / n, y / n, z / n)
    }

    private fun norm(v: FloatArray): FloatArray {
        val len = sqrt((v[0] * v[0] + v[1] * v[1] + v[2] * v[2]).toDouble()).toFloat()
        return floatArrayOf(v[0] / len, v[1] / len, v[2] / len)
    }

    private fun cross(a: FloatArray, b: FloatArray): FloatArray =
        floatArrayOf(
            a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0],
        )

    private fun sub(a: FloatArray, b: FloatArray): FloatArray =
        floatArrayOf(a[0] - b[0], a[1] - b[1], a[2] - b[2])

    private fun scale(v: FloatArray, s: Float): FloatArray =
        floatArrayOf(v[0] * s, v[1] * s, v[2] * s)

    private fun dot(a: FloatArray, b: FloatArray): Float =
        a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}
