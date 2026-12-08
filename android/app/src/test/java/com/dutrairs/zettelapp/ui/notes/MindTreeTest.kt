package com.dutrairs.zettelapp.ui.notes

import com.dutrairs.zettelapp.core.MindNode
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class MindTreeTest {
    private fun n(id: String, vararg children: MindNode) = MindNode(id, id.uppercase(), children.toList())

    /** The tree as text: "r(a(c) b)". */
    private fun shape(node: MindNode?): String = when {
        node == null -> "-"
        node.children.isEmpty() -> node.id
        else -> node.id + "(" + node.children.joinToString(" ") { shape(it) } + ")"
    }

    private val tree = n("r", n("a", n("c")), n("b"))

    @Test
    fun linesListTheOutlineInOrder() {
        val lines = MindTree.lines(tree)
        assertEquals(listOf("r" to 0, "a" to 1, "c" to 2, "b" to 1), lines.map { it.node.id to it.depth })
        assertEquals(listOf(null, "r", "a", "r"), lines.map { it.parent })
        assertEquals(0, MindTree.count(null))
        assertEquals(2, MindTree.height(tree))
    }

    @Test
    fun childrenAndSiblingsGoWhereTheDesktopPutsThem() {
        assertEquals("r(a(c x) b)", shape(MindTree.addChild(tree, "a", MindNode("x"))))
        assertEquals("r(a(c) x b)", shape(MindTree.addSibling(tree, "a", MindNode("x"))))
        // The central idea has no siblings: it gets a child instead.
        assertEquals("r(a(c) b x)", shape(MindTree.addSibling(tree, "r", MindNode("x"))))
    }

    @Test
    fun removeTakesTheIdeasUnderIt() {
        assertEquals("r(b)", shape(MindTree.remove(tree, "a")))
        assertNull(MindTree.remove(tree, "r"))
        assertEquals("r(a(c) b)", shape(tree)) // the old tree stays as it was, for undo
    }

    @Test
    fun renameAndLinkChangeOneIdea() {
        val renamed = MindTree.rename(tree, "c", "New")
        assertEquals("New", MindTree.find(renamed, "c")!!.node.text)
        val linked = MindTree.link(renamed, "b", "20250101120000")
        assertEquals("20250101120000", MindTree.find(linked, "b")!!.node.note)
        assertNull(MindTree.find(MindTree.link(linked, "b", null), "b")!!.node.note)
    }

    @Test
    fun moveIndentAndOutdent() {
        assertEquals("r(b a(c))", shape(MindTree.move(tree, "b", -1)))
        assertEquals("r(a(c) b)", shape(MindTree.move(tree, "b", 1))) // already last
        assertEquals("r(a(c b))", shape(MindTree.indent(tree, "b")))
        assertEquals("r(a(c) b)", shape(MindTree.indent(tree, "a"))) // no sibling before it
        assertEquals("r(a c b)", shape(MindTree.outdent(tree, "c")))
        assertEquals("r(a(c) b)", shape(MindTree.outdent(tree, "a"))) // the central idea's children stay
    }

    @Test
    fun newIdsAreLikeTheCoresOnes() {
        val id = MindTree.node("x").id
        assertEquals(12, id.length)
        assertTrue(id.all { it.isLetterOrDigit() })
    }
}
