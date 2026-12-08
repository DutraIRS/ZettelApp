package com.dutrairs.zettelapp.ui.notes

import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import com.dutrairs.zettelapp.core.MindNode
import org.junit.Assert.assertEquals
import org.junit.Test

class MindLayoutsTest {
    private fun n(id: String, vararg children: MindNode) = MindNode(id, id, children.toList())

    @Test
    fun columnsByDepthLeavesStackedParentsCentred() {
        val tree = n("r", n("a", n("c"), n("d")), n("b"))
        // The central idea is 20 wide, every other one 10; all are 10 high.
        val layout = MindLayouts.place(tree, gapX = 5f, gapY = 2f) { node, depth ->
            MindLayouts.Measured(node.text, Size(if (depth == 0) 20f else 10f, 10f))
        }
        val at = layout.boxes.associate { it.id to it.rect }
        assertEquals(Rect(40f, 0f, 50f, 10f), at["c"])
        assertEquals(Rect(40f, 12f, 50f, 22f), at["d"])
        assertEquals(Rect(25f, 24f, 35f, 34f), at["b"])
        assertEquals(Rect(25f, 6f, 35f, 16f), at["a"]) // centred on c and d
        assertEquals(Rect(0f, 12f, 20f, 22f), at["r"]) // centred on a's span and b
        assertEquals(mapOf("r" to 0, "a" to 0, "c" to 0, "d" to 0, "b" to 1), layout.boxes.associate { it.id to it.branch })
        assertEquals(4, layout.edges.size)
        assertEquals(Rect(0f, 0f, 50f, 34f), layout.bounds)
    }
}
