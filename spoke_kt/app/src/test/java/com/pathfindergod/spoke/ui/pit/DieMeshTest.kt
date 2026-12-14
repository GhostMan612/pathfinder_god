// ============================================================
// As Above, So Below. As Within, So Without.
// The Future Dictates the Past and the Past is Always Present.
// ============================================================

package com.pathfindergod.spoke.ui.pit

import com.pathfindergod.spoke.ui.dice.Die
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.acos
import kotlin.math.roundToInt
import kotlin.math.sqrt

class DieMeshTest {

    private data class Expectation(
        val faces: Int,
        val numbers: List<Int>,
        val pairSum: Int?,
    )

    private val expectations = mapOf(
        Die.D4 to Expectation(4, (1..4).toList(), null),
        Die.D6 to Expectation(6, (1..6).toList(), 7),
        Die.D8 to Expectation(8, (1..8).toList(), 9),
        Die.D10 to Expectation(10, (1..10).toList(), 11),
        Die.D12 to Expectation(12, (1..12).toList(), 13),
        Die.D20 to Expectation(20, (1..20).toList(), 21),
    )

    @Test
    fun everyDieBuildsCleanly() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            val expect = expectations.getValue(die)
            assertEquals(expect.faces, expect.faces.let { mesh.faceNumbers.size })
            assertEquals(expect.numbers.sorted(), mesh.faceNumbers.sorted().toList())
            val tris = mesh.indices.size / 3
            assertEquals(tris * 9, mesh.positions.size)
            assertEquals(tris * 6, mesh.uvs.size)
            assertEquals(expect.faces, mesh.faceKinds.size)
            assertEquals(expect.faces, mesh.facePoints.size)
            mesh.uvs.forEach { uv -> assertTrue("$die uv $uv", uv >= 0f && uv <= 1f) }
        }
    }

    @Test
    fun facesWoundOutward() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            mesh.facePoints.forEach { corners ->
                val n = newell(corners)
                val c = centroidOf(corners)
                assertTrue(
                    "$die outward ${n[0] * c[0] + n[1] * c[1] + n[2] * c[2]}",
                    n[0] * c[0] + n[1] * c[1] + n[2] * c[2] > 0f,
                )
            }
        }
    }

    @Test
    fun quadFacesArePlanar() {
        for (die in listOf(Die.D6, Die.D10, Die.D12)) {
            val mesh = DieMeshBuilder.build(die)
            mesh.facePoints.forEach { corners ->
                val a = corners[0]
                val b = corners[1]
                val c = corners[2]
                val d = corners[3 % corners.size]
                val volume = scalarTriple(sub(b, a), sub(c, a), sub(d, a))
                assertTrue("$die planar $volume", kotlin.math.abs(volume) < 1e-4f)
            }
        }
    }

    @Test
    fun oppositeFacesSumCorrectly() {
        for (die in Die.entries) {
            val sum = expectations.getValue(die).pairSum ?: continue
            val mesh = DieMeshBuilder.build(die)
            val normals = mesh.facePoints.map { newell(it) }
            for (i in mesh.faceNumbers.indices) {
                val mate = normals.indices.first { k ->
                    k != i && dot(normals[i], normals[k]) < -0.999f
                }
                assertEquals(
                    "$die faces $i/$mate",
                    sum,
                    mesh.faceNumbers[i] + mesh.faceNumbers[mate],
                )
            }
        }
    }

    @Test
    fun centroidNormalsAreUnitLengthAndOutward() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            assertEquals("$die centroid count", mesh.faceCount * 3, mesh.centroidNormals.size)
            for (face in 0 until mesh.faceCount) {
                val n = mesh.centroidNormal(face)
                assertEquals("$die $face length", 1f, norm(n), 1e-4f)
                val c = centroidOf(mesh.facePoints[face])
                assertTrue("$die $face outward ${dot(n, c)}", dot(n, c) > 0f)
            }
        }
    }

    @Test
    fun centroidNormalsAgreeWithFacePlaneNormalsWithinBevelTolerance() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            for (face in 0 until mesh.faceCount) {
                val n = mesh.centroidNormal(face)
                val plane = newell(mesh.facePoints[face])
                val angle = Math.toDegrees(
                    acos(dot(n, plane).coerceIn(-1f, 1f).toDouble()),
                )
                assertTrue("$die $face centroid vs plane $angle", angle < 25.0)
            }
        }
    }

    @Test
    fun centroidNormalsAreDistinctWithinEachSolid() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            for (a in 0 until mesh.faceCount) {
                for (b in a + 1 until mesh.faceCount) {
                    val agreement = dot(mesh.centroidNormal(a), mesh.centroidNormal(b))
                    assertTrue("$die $a/$b duplicated $agreement", agreement < 0.999f)
                }
            }
        }
    }

    @Test
    fun centroidNormalsForOppositeFacesAreAntiparallel() {
        for (die in Die.entries) {
            val sum = expectations.getValue(die).pairSum ?: continue
            val mesh = DieMeshBuilder.build(die)
            val floor = oppositeFloor[die] ?: -0.999f
            for (face in 0 until mesh.faceCount) {
                val mate = mesh.faceIndexOf(sum - mesh.faceNumbers[face])
                assertNotNull("$die mate of ${mesh.faceNumbers[face]}", mate)
                val alignment = dot(
                    mesh.centroidNormal(face),
                    mesh.centroidNormal(mate!!),
                )
                assertTrue(
                    "$die ${mesh.faceNumbers[face]}/$sum alignment $alignment",
                    alignment < floor,
                )
            }
        }
    }

    @Test
    fun everyRollableValueResolvesToExactlyOneCentroidNormal() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            val rollable = 1..die.sides
            assertEquals(
                "$die rollable count",
                mesh.faceCount,
                rollable.count(),
            )
            for (value in rollable) {
                assertEquals("$die $value occurrences", 1, mesh.faceNumbers.count { it == value })
                val index = mesh.faceIndexOf(value)
                assertTrue("$die $value missing", index >= 0)
                val n = mesh.centroidNormalFor(value)
                assertNotNull("$die $value normal", n)
                assertEquals("$die $value normal length", 1f, norm(n!!), 1e-4f)
            }
        }
    }

    @Test
    fun solidsAreInscribedInTheUnitSphere() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            var longest = 0f
            var i = 0
            while (i < mesh.positions.size) {
                val p = floatArrayOf(
                    mesh.positions[i],
                    mesh.positions[i + 1],
                    mesh.positions[i + 2],
                )
                val r = norm(p)
                assertTrue("$die vertex $r", r <= 1.0001f)
                longest = maxOf(longest, r)
                i += 3
            }
            assertEquals("$die circumscribed", 1f, longest, 1e-4f)
        }
    }

    @Test
    fun faceFacingRotationAimsEveryCentroidNormalAtTheCamera() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            for (face in 0 until mesh.faceCount) {
                val n = mesh.centroidNormal(face)
                for (target in CAMERA_TARGETS) {
                    val q = PitTransform.faceFacingRotation(n, target)
                    val aimed = PitTransform.rotate(q, n)
                    val error = kotlin.math.abs(
                        PitTransform.dot(aimed, target) - 1f,
                    )
                    assertTrue(
                        "$die $face -> ${target.toList()} off by $error",
                        error < 1e-4f,
                    )
                }
            }
        }
    }

    @Test
    fun faceFacingRotationIsAPureRotation() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            for (face in 0 until mesh.faceCount) {
                val n = mesh.centroidNormal(face)
                for (target in CAMERA_TARGETS) {
                    val m = PitTransform.toMatrix(
                        PitTransform.faceFacingRotation(n, target),
                    )
                    val cx = floatArrayOf(m[0], m[4], m[8])
                    val cy = floatArrayOf(m[1], m[5], m[9])
                    val cz = floatArrayOf(m[2], m[6], m[10])
                    assertEquals("$die $face col0", 1f, norm(cx), 1e-4f)
                    assertEquals("$die $face col1", 1f, norm(cy), 1e-4f)
                    assertEquals("$die $face col2", 1f, norm(cz), 1e-4f)
                    assertEquals("$die $face x.y", 0f, dot(cx, cy), 1e-4f)
                    assertEquals("$die $face x.z", 0f, dot(cx, cz), 1e-4f)
                    assertEquals("$die $face y.z", 0f, dot(cy, cz), 1e-4f)
                    assertEquals("$die $face det", 1f, PitTransform.determinant3(m), 1e-4f)
                }
            }
        }
    }

    @Test
    fun tangentQuaternionsDecodeToFlatFaceFrames() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            val vertices = mesh.indices.size
            assertEquals("$die tangent count", vertices * 4, mesh.tangents.size)
            var tri = 0
            while (tri < vertices) {
                val p = Array(3) { corner ->
                    floatArrayOf(
                        mesh.positions[(tri + corner) * 3],
                        mesh.positions[(tri + corner) * 3 + 1],
                        mesh.positions[(tri + corner) * 3 + 2],
                    )
                }
                val faceNormal = PitTransform.normalizeDirection(
                    PitTransform.cross(sub(p[1], p[0]), sub(p[2], p[0])),
                )
                for (corner in 0 until 3) {
                    val slot = (tri + corner) * 4
                    val q = floatArrayOf(
                        mesh.tangents[slot],
                        mesh.tangents[slot + 1],
                        mesh.tangents[slot + 2],
                        mesh.tangents[slot + 3],
                    )
                    val decodedNormal = decodeQuaternionNormal(q)
                    val decodedTangent = decodeQuaternionTangent(q)
                    assertEquals(
                        "$die tri $tri corner $corner normal",
                        1f,
                        dot(decodedNormal, faceNormal),
                        1e-3f,
                    )
                    assertEquals(
                        "$die tri $tri corner $corner tangent length",
                        1f,
                        norm(decodedTangent),
                        1e-3f,
                    )
                    assertEquals(
                        "$die tri $tri corner $corner tangent orthog",
                        0f,
                        dot(decodedTangent, decodedNormal),
                        1e-3f,
                    )
                }
                tri += 3
            }
        }
    }

    @Test
    fun centroidNormalsMatchTheCapturedBuildTimeTable() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            val expected = golden.getValue(die)
            assertEquals("$die golden face count", expected.size, mesh.faceCount)
            for (face in 0 until mesh.faceCount) {
                val want = expected[face]
                val got = mesh.centroidNormal(face)
                for (axis in 0 until 3) {
                    assertEquals(
                        "$die face $face axis $axis (face number ${mesh.faceNumbers[face]})",
                        want[axis],
                        got[axis],
                        GOLDEN_TOLERANCE,
                    )
                }
            }
        }
    }

    @Test
    fun faceNumbersMatchTheCapturedBuildTimeTable() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            assertEquals(
                "$die face numbering",
                goldenNumbers.getValue(die).toList(),
                mesh.faceNumbers.toList(),
            )
        }
    }

    @Test
    fun everyCentroidNormalIsTheUnitDirectionOfItsFaceCentroid() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            for (face in 0 until mesh.faceCount) {
                val c = centroidOf(mesh.facePoints[face])
                val expected = floatArrayOf(c[0] / norm(c), c[1] / norm(c), c[2] / norm(c))
                val got = mesh.centroidNormal(face)
                for (axis in 0 until 3) {
                    assertEquals(
                        "$die $face axis $axis",
                        expected[axis],
                        got[axis],
                        1e-5f,
                    )
                }
            }
        }
    }

    @Test
    fun everyCentroidNormalStaysInsideItsOwnAtlasTile() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            val grid = DieTexture.atlasGrid(mesh)
            for (face in 0 until mesh.faceCount) {
                val cell = grid.tileOf(face)
                val corners = DieAtlas.cornerCount(mesh.faceKinds[face])
                val span = 0.8f
                for (corner in 0 until corners) {
                    val (fx, fy) = DieMeshBuilder.tileCorner(mesh.faceKinds[face], corner)
                    val localX = cell.uvX(fx)
                    val localY = cell.uvY(fy)
                    assertTrue("$die $face u $localX", localX > 0f && localX < 1f)
                    assertTrue("$die $face v $localY", localY > 0f && localY < 1f)
                    assertEquals("$die $face col", cell.col, colOfU(localX, grid.cols))
                    assertEquals("$die $face row", cell.row, rowOfV(localY, grid.rows))
                }
                assertTrue(
                    "$die $face tile span $span",
                    cell.centreX - cell.left > 0 && cell.centreY - cell.top > 0,
                )
            }
        }
    }

    @Test
    fun everyAtlasTileKeepsItsNumberInsideTheFacePolygon() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            for (face in 0 until mesh.faceCount) {
                val kind = mesh.faceKinds[face]
                assertTrue(
                    "$die face $face number painted outside the face",
                    DieAtlas.containsLocal(kind, 0.5f, 0.5f),
                )
            }
        }
    }

    @Test
    fun everyTriangleIsWoundOutwardSoBackFaceCullingIsSafe() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            val triangles = mesh.indices.size / 3
            for (tri in 0 until triangles) {
                val a = vertex(mesh, tri * 3)
                val b = vertex(mesh, tri * 3 + 1)
                val c = vertex(mesh, tri * 3 + 2)
                val n = PitTransform.normalizeDirection(
                    PitTransform.cross(sub(b, a), sub(c, a)),
                )
                val g = PitTransform.normalizeDirection(
                    floatArrayOf(
                        (a[0] + b[0] + c[0]) / 3f,
                        (a[1] + b[1] + c[1]) / 3f,
                        (a[2] + b[2] + c[2]) / 3f,
                    ),
                )
                assertTrue(
                    "$die tri $tri inward ${dot(n, g)}",
                    dot(n, g) > 0.1f,
                )
            }
        }
    }

    @Test
    fun everyDieIsWatertightTwoManifold() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            val edges = HashMap<String, Int>()
            val directed = HashMap<String, Int>()
            for (tri in 0 until mesh.indices.size / 3) {
                val v = intArrayOf(
                    mesh.indices[tri * 3].toInt(),
                    mesh.indices[tri * 3 + 1].toInt(),
                    mesh.indices[tri * 3 + 2].toInt(),
                )
                for (corner in 0 until 3) {
                    val a = vertexKey(mesh, v[corner])
                    val b = vertexKey(mesh, v[(corner + 1) % 3])
                    val undirected = if (a < b) "$a|$b" else "$b|$a"
                    edges[undirected] = (edges[undirected] ?: 0) + 1
                    directed["$a>$b"] = (directed["$a>$b"] ?: 0) + 1
                }
            }
            val badEdges = edges.filter { it.value != 2 }
            assertTrue("$die open/non-manifold edges=${badEdges.keys.take(6)}", badEdges.isEmpty())
            val sameDirection = edges.filter { entry ->
                val parts = entry.key.split("|")
                (directed["${parts[0]}>${parts[1]}"] ?: 0) == 2 ||
                    (directed["${parts[1]}>${parts[0]}"] ?: 0) == 2
            }
            assertTrue("$die same-direction edges=${sameDirection.keys.take(6)}", sameDirection.isEmpty())
        }
    }

    @Test
    fun everyFaceIsCoplanarWithOutwardUniformNormal() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            val faceNormals = mesh.facePoints.map { corners ->
                val n = PitTransform.normalizeDirection(
                    PitTransform.cross(sub(corners[1], corners[0]), sub(corners[2], corners[0])),
                )
                val center = centroidOf(corners)
                assertTrue("$die inward face dot=${dot(n, center)}", dot(n, center) > 0f)
                for (point in corners) {
                    assertTrue(
                        "$die non-coplanar vertex offset=${dot(sub(point, corners[0]), n)}",
                        kotlin.math.abs(dot(sub(point, corners[0]), n)) < 1e-4f,
                    )
                }
                n
            }
            for (tri in 0 until mesh.indices.size / 3) {
                val a = vertex(mesh, tri * 3)
                val b = vertex(mesh, tri * 3 + 1)
                val c = vertex(mesh, tri * 3 + 2)
                val triangleNormal = PitTransform.normalizeDirection(
                    PitTransform.cross(sub(b, a), sub(c, a)),
                )
                val agreement = faceNormals.maxOf { dot(triangleNormal, it) }
                assertTrue(
                    "$die tri $tri normal agreement=$agreement",
                    agreement >= 0.9999f,
                )
            }
        }
    }

    @Test
    fun everyVertexUvStaysInsideItsAtlasCell() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            val vertices = mesh.indices.size
            for (v in 0 until vertices) {
                val u = mesh.uvs[v * 2]
                val w = mesh.uvs[v * 2 + 1]
                assertTrue("$die u $u", u > 0f && u < 1f)
                assertTrue("$die v $w", w > 0f && w < 1f)
                val localU = u * mesh.cols - (u * mesh.cols).toInt()
                val localV = w * mesh.rows - (w * mesh.rows).toInt()
                assertTrue("$die local u $localU", localU > 0.05f && localU < 0.95f)
                assertTrue("$die local v $localV", localV > 0.05f && localV < 0.95f)
            }
        }
    }

    @Test
    fun faceUvsMatchMeshUvsAndEncloseTheNumeral() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            assertEquals("$die face uv groups", mesh.faceCount, mesh.faceUvs.size)
            val faceKeys = mesh.facePoints.map { corners ->
                corners.map { point -> pointKey(point) }.toSet()
            }
            for (face in 0 until mesh.faceCount) {
                val corners = mesh.faceUvs[face]
                assertEquals(
                    "$die face $face corner count",
                    DieAtlas.cornerCount(mesh.faceKinds[face]),
                    corners.size,
                )
                for (corner in corners) {
                    assertTrue("$die face $face uv x ${corner[0]}", corner[0] > 0.13f && corner[0] < 0.87f)
                    assertTrue("$die face $face uv y ${corner[1]}", corner[1] > 0.13f && corner[1] < 0.87f)
                }
                assertTrue(
                    "$die face $face numeral outside polygon",
                    projectedInside(corners, 0.5f, 0.5f),
                )
            }
            for (tri in 0 until mesh.indices.size / 3) {
                val offsets = (0 until 3).map { tri * 3 + it }
                val keys = offsets.map { vertexKey(mesh, it) }
                val face = faceKeys.indexOfFirst { keys.all(it::contains) }
                assertTrue("$die tri $tri belongs to no face", face >= 0)
                for (corner in 0 until 3) {
                    val localIndex = mesh.facePoints[face].indexOfFirst {
                        pointKey(it) == keys[corner]
                    }
                    assertTrue("$die tri $tri corner $localIndex", localIndex >= 0)
                    val local = mesh.faceUvs[face][localIndex]
                    assertEquals(
                        "$die tri $tri uv u",
                        (face % mesh.cols + local[0]) / mesh.cols,
                        mesh.uvs[offsets[corner] * 2],
                        1e-5f,
                    )
                    assertEquals(
                        "$die tri $tri uv v",
                        (face / mesh.cols + local[1]) / mesh.rows,
                        mesh.uvs[offsets[corner] * 2 + 1],
                        1e-5f,
                    )
                }
            }
        }
    }

    @Test
    fun everyFaceGlyphBasisIsRightHanded() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            assertEquals("$die glyph up count", mesh.faceCount, mesh.faceUps.size)
            for (face in 0 until mesh.faceCount) {
                val corners = mesh.facePoints[face]
                val normal = PitTransform.normalizeDirection(
                    PitTransform.cross(sub(corners[1], corners[0]), sub(corners[2], corners[0])),
                )
                val up = mesh.faceUps[face]
                assertEquals("$die face $face up length", 1f, norm(up), 1e-4f)
                assertTrue("$die face $face up perpendicular", kotlin.math.abs(dot(up, normal)) < 1e-4f)
                val right = PitTransform.normalizeDirection(
                    floatArrayOf(
                        up[1] * normal[2] - up[2] * normal[1],
                        up[2] * normal[0] - up[0] * normal[2],
                        up[0] * normal[1] - up[1] * normal[0],
                    ),
                )
                val handedness = dot(
                    floatArrayOf(
                        right[1] * up[2] - right[2] * up[1],
                        right[2] * up[0] - right[0] * up[2],
                        right[0] * up[1] - right[1] * up[0],
                    ),
                    normal,
                )
                assertTrue("$die face $face handedness=$handedness", handedness > 0.99f)
                val center = centroidOf(corners)
                for (corner in corners.indices) {
                    val offset = sub(corners[corner], center)
                    val uLocal = mesh.faceUvs[face][corner][0]
                    val vLocal = mesh.faceUvs[face][corner][1]
                    assertTrue(
                        "$die face $face corner $corner u direction",
                        (uLocal - 0.5f) * dot(offset, right) >= -1e-5f,
                    )
                    assertTrue(
                        "$die face $face corner $corner v direction",
                        (vLocal - 0.5f) * dot(offset, up) <= 1e-5f,
                    )
                }
            }
        }
    }

    @Test
    fun everyTriangleUvWindingIsConsistentAndUnMirrored() {
        for (die in Die.entries) {
            val mesh = DieMeshBuilder.build(die)
            var expected = 0f
            for (tri in 0 until mesh.indices.size / 3) {
                val base = tri * 3
                val u0 = mesh.uvs[base * 2]
                val v0 = mesh.uvs[base * 2 + 1]
                val u1 = mesh.uvs[(base + 1) * 2]
                val v1 = mesh.uvs[(base + 1) * 2 + 1]
                val u2 = mesh.uvs[(base + 2) * 2]
                val v2 = mesh.uvs[(base + 2) * 2 + 1]
                val uvCross = (u1 - u0) * (v2 - v0) - (v1 - v0) * (u2 - u0)
                assertTrue("$die tri $tri degenerate uv", kotlin.math.abs(uvCross) > 1e-9f)
                if (expected == 0f) expected = kotlin.math.sign(uvCross)
                assertEquals("$die tri $tri uv winding", expected, kotlin.math.sign(uvCross))
            }
            assertEquals("$die canvas v increases downward", -1f, expected)
        }
    }

    @Test
    fun filamentMatrixUsesColumnMajorWithTranslationInTheLastColumn() {
        val q = PitTransform.axisAngle(floatArrayOf(0.3f, 0.8f, 0.5f), 1.1f)
        val v = floatArrayOf(0.4f, -0.7f, 0.2f)
        val placed = PitTransform.toFilamentMatrix(q, 0f, PitWorld.DIE_Y, 0f)
        assertEquals(0f, placed[12], 0f)
        assertEquals(PitWorld.DIE_Y, placed[13], 0f)
        assertEquals(0f, placed[14], 0f)
        assertEquals(1f, placed[15], 0f)
        assertEquals(PitWorld.DIE_Y, placed[13], 0f)
        for (row in 0 until 3) {
            for (col in 0 until 3) {
                var columnLength = 0f
                for (r in 0 until 3) columnLength += placed[r * 4 + col] * placed[r * 4 + col]
                assertEquals(
                    "column $col length",
                    1f,
                    kotlin.math.sqrt(columnLength),
                    1e-4f,
                )
            }
            for (col in row + 1 until 3) {
                var shared = 0f
                for (r in 0 until 3) shared += placed[r * 4 + row] * placed[r * 4 + col]
                assertEquals("columns $row/$col orthogonal", 0f, shared, 1e-4f)
            }
            assertEquals("row $row w", 0f, placed[row * 4 + 3], 0f)
        }
        val moved = PitTransform.applyMatrix(placed, floatArrayOf(v[0], v[1], v[2], 1f))
        val rotated = PitTransform.rotate(q, v)
        for (axis in 0 until 3) {
            assertEquals("axis $axis", rotated[axis] + PitWorld.DIE_Y * axisShim(axis), moved[axis], 1e-4f)
        }
    }

    private fun axisShim(axis: Int): Float = if (axis == 1) 1f else 0f

    private fun vertex(mesh: DieMesh, index: Int): FloatArray = floatArrayOf(
        mesh.positions[index * 3],
        mesh.positions[index * 3 + 1],
        mesh.positions[index * 3 + 2],
    )

    private fun vertexKey(mesh: DieMesh, index: Int): String = buildString {
        append((mesh.positions[index * 3] * 10000f).roundToInt())
        append(',')
        append((mesh.positions[index * 3 + 1] * 10000f).roundToInt())
        append(',')
        append((mesh.positions[index * 3 + 2] * 10000f).roundToInt())
    }

    private fun pointKey(point: FloatArray): String = buildString {
        append((point[0] * 10000f).roundToInt())
        append(',')
        append((point[1] * 10000f).roundToInt())
        append(',')
        append((point[2] * 10000f).roundToInt())
    }

    private fun projectedInside(polygon: List<FloatArray>, x: Float, y: Float): Boolean {
        var positive = 0
        var negative = 0
        for (i in polygon.indices) {
            val j = (i + 1) % polygon.size
            val ax = polygon[i][0]
            val ay = polygon[i][1]
            val bx = polygon[j][0]
            val by = polygon[j][1]
            val cross = (bx - ax) * (y - ay) - (by - ay) * (x - ax)
            if (cross > 0f) positive++ else if (cross < 0f) negative++
        }
        return positive == 0 || negative == 0
    }

    private fun decodeQuaternionNormal(q: FloatArray): FloatArray = floatArrayOf(
        2f * (q[0] * q[2] + q[1] * q[3]),
        2f * (q[1] * q[2] - q[0] * q[3]),
        1f - 2f * (q[0] * q[0] + q[1] * q[1]),
    )

    private fun decodeQuaternionTangent(q: FloatArray): FloatArray = floatArrayOf(
        1f - 2f * (q[1] * q[1] + q[2] * q[2]),
        2f * (q[0] * q[1] + q[2] * q[3]),
        2f * (q[0] * q[2] - q[1] * q[3]),
    )

    private fun colOfU(u: Float, cols: Int): Int =
        ((u * cols).toInt() + cols) % cols

    private fun rowOfV(v: Float, rows: Int): Int = rows - 1 - ((v * rows).toInt() % rows)

    private fun newell(corners: List<FloatArray>): FloatArray {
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
        val len = sqrt((nx * nx + ny * ny + nz * nz).toDouble()).toFloat()
        return floatArrayOf(nx / len, ny / len, nz / len)
    }

    private fun centroidOf(corners: List<FloatArray>): FloatArray {
        var x = 0f
        var y = 0f
        var z = 0f
        corners.forEach { x += it[0]; y += it[1]; z += it[2] }
        val n = corners.size.toFloat()
        return floatArrayOf(x / n, y / n, z / n)
    }

    private fun sub(a: FloatArray, b: FloatArray): FloatArray =
        floatArrayOf(a[0] - b[0], a[1] - b[1], a[2] - b[2])

    private fun scalarTriple(a: FloatArray, b: FloatArray, c: FloatArray): Float =
        a[0] * (b[1] * c[2] - b[2] * c[1]) -
            a[1] * (b[0] * c[2] - b[2] * c[0]) +
            a[2] * (b[0] * c[1] - b[1] * c[0])

    private fun dot(a: FloatArray, b: FloatArray): Float =
        a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

    private fun norm(v: FloatArray): Float =
        sqrt((v[0] * v[0] + v[1] * v[1] + v[2] * v[2]).toDouble()).toFloat()

    private companion object {
        const val GOLDEN_TOLERANCE = 1e-3f

        val CAMERA_TARGETS: List<FloatArray> = listOf(
            floatArrayOf(0f, 0f, 1f),
            floatArrayOf(0f, 0f, -1f),
            floatArrayOf(1f, 0f, 0f),
            floatArrayOf(0f, 1f, 0f),
            floatArrayOf(0f, -1f, 0f),
            PitTransform.normalizeDirection(floatArrayOf(1f, 1f, 1f)),
            PitTransform.normalizeDirection(floatArrayOf(-0.3f, 0.8f, -0.5f)),
        )

        val oppositeFloor: Map<Die, Float> = mapOf(
            Die.D10 to -0.9995f,
        )

        val golden: Map<Die, List<FloatArray>> = mapOf(
            Die.D4 to listOf(
                floatArrayOf(-0.577350f, -0.577350f, -0.577350f),
                floatArrayOf(-0.577350f, +0.577350f, +0.577350f),
                floatArrayOf(+0.577350f, -0.577350f, +0.577350f),
                floatArrayOf(+0.577350f, +0.577350f, -0.577350f),
            ),
            Die.D6 to listOf(
                floatArrayOf(+1.000000f, +0.000000f, +0.000000f),
                floatArrayOf(-1.000000f, +0.000000f, +0.000000f),
                floatArrayOf(+0.000000f, +1.000000f, +0.000000f),
                floatArrayOf(+0.000000f, -1.000000f, +0.000000f),
                floatArrayOf(+0.000000f, +0.000000f, +1.000000f),
                floatArrayOf(+0.000000f, +0.000000f, -1.000000f),
            ),
            Die.D8 to listOf(
                floatArrayOf(+0.577350f, +0.577350f, +0.577350f),
                floatArrayOf(-0.577350f, +0.577350f, +0.577350f),
                floatArrayOf(-0.577350f, -0.577350f, +0.577350f),
                floatArrayOf(+0.577350f, -0.577350f, +0.577350f),
floatArrayOf(+0.577350f, +0.577350f, -0.577350f),
        floatArrayOf(-0.577350f, +0.577350f, -0.577350f),
        floatArrayOf(-0.577350f, -0.577350f, -0.577350f),
        floatArrayOf(+0.577350f, -0.577350f, -0.577350f),
            ),
            Die.D10 to listOf(
                floatArrayOf(+0.729666f, +0.431909f, +0.530134f),
                floatArrayOf(-0.278708f, +0.431909f, +0.857774f),
                floatArrayOf(-0.901917f, +0.431909f, +0.000000f),
                floatArrayOf(-0.278708f, +0.431909f, -0.857774f),
                floatArrayOf(+0.729666f, +0.431909f, -0.530134f),
                floatArrayOf(+0.901917f, -0.431909f, -0.000000f),
                floatArrayOf(+0.278708f, -0.431909f, +0.857774f),
                floatArrayOf(-0.729666f, -0.431909f, +0.530134f),
                floatArrayOf(-0.729666f, -0.431909f, -0.530134f),
                floatArrayOf(+0.278708f, -0.431909f, -0.857774f),
            ),
            Die.D12 to listOf(
                floatArrayOf(-0.525731f, +0.850651f, +0.000000f),
                floatArrayOf(+0.525731f, +0.850651f, +0.000000f),
                floatArrayOf(-0.525731f, -0.850651f, +0.000000f),
                floatArrayOf(+0.525731f, -0.850651f, +0.000000f),
                floatArrayOf(+0.000000f, -0.525731f, +0.850651f),
                floatArrayOf(+0.000000f, +0.525731f, +0.850651f),
                floatArrayOf(+0.000000f, -0.525731f, -0.850651f),
                floatArrayOf(+0.000000f, +0.525731f, -0.850651f),
                floatArrayOf(+0.850651f, +0.000000f, -0.525731f),
                floatArrayOf(+0.850651f, +0.000000f, +0.525731f),
                floatArrayOf(-0.850651f, +0.000000f, -0.525731f),
                floatArrayOf(-0.850651f, +0.000000f, +0.525731f),
            ),
            Die.D20 to listOf(
                floatArrayOf(-0.577350f, +0.577350f, +0.577350f),
                floatArrayOf(+0.000000f, +0.934172f, +0.356822f),
                floatArrayOf(+0.000000f, +0.934172f, -0.356822f),
                floatArrayOf(-0.577350f, +0.577350f, -0.577350f),
                floatArrayOf(-0.934172f, +0.356822f, +0.000000f),
                floatArrayOf(+0.577350f, +0.577350f, +0.577350f),
                floatArrayOf(-0.356822f, +0.000000f, +0.934172f),
                floatArrayOf(-0.934172f, -0.356822f, +0.000000f),
                floatArrayOf(-0.356822f, +0.000000f, -0.934172f),
                floatArrayOf(+0.577350f, +0.577350f, -0.577350f),
                floatArrayOf(+0.577350f, -0.577350f, +0.577350f),
                floatArrayOf(+0.000000f, -0.934172f, +0.356822f),
                floatArrayOf(+0.000000f, -0.934172f, -0.356822f),
                floatArrayOf(+0.577350f, -0.577350f, -0.577350f),
                floatArrayOf(+0.934172f, -0.356822f, +0.000000f),
                floatArrayOf(+0.356822f, +0.000000f, +0.934172f),
                floatArrayOf(-0.577350f, -0.577350f, +0.577350f),
                floatArrayOf(-0.577350f, -0.577350f, -0.577350f),
                floatArrayOf(+0.356822f, +0.000000f, -0.934172f),
                floatArrayOf(+0.934172f, +0.356822f, +0.000000f),
            ),
        )

        val goldenNumbers: Map<Die, List<Int>> = mapOf(
            Die.D4 to listOf(1, 2, 3, 4),
            Die.D6 to listOf(1, 6, 2, 5, 3, 4),
            Die.D8 to listOf(1, 2, 3, 4, 6, 5, 8, 7),
            Die.D10 to listOf(1, 2, 3, 4, 5, 8, 7, 6, 10, 9),
            Die.D12 to listOf(1, 2, 11, 12, 3, 4, 9, 10, 5, 6, 7, 8),
            Die.D20 to listOf(
                1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 17, 18, 19, 20, 16, 12, 11, 15, 14, 13,
            ),
        )
    }
}
