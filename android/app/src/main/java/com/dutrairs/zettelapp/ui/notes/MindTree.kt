package com.dutrairs.zettelapp.ui.notes

import com.dutrairs.zettelapp.core.MindNode
import java.util.UUID

/**
 * Edits of a mind map's tree, the way the desktop's mind map makes them
 * (zettelapp/ui/mindmap.py): each returns a new tree and leaves the old one as it was, so the
 * editor keeps the old ones for *Undo*. Plain Kotlin: the unit tests run it on the JVM.
 */
object MindTree {
    /** A new idea, with an id like core.models.new_mindmap_node's. */
    fun node(text: String, note: String? = null): MindNode =
        MindNode(UUID.randomUUID().toString().replace("-", "").take(12), text, emptyList(), note)

    /** One line of the outline: an idea and how deep it sits (the central idea is 0). */
    data class Line(val node: MindNode, val depth: Int, val parent: String?)

    fun lines(root: MindNode?): List<Line> {
        val out = ArrayList<Line>()
        fun walk(node: MindNode, depth: Int, parent: String?) {
            out += Line(node, depth, parent)
            node.children.forEach { walk(it, depth + 1, node.id) }
        }
        root?.let { walk(it, 0, null) }
        return out
    }

    fun count(root: MindNode?): Int = lines(root).size

    fun find(root: MindNode?, id: String?): Line? = lines(root).firstOrNull { it.node.id == id }

    /** [root] with the idea [id] replaced by what [change] makes of it. */
    fun update(root: MindNode, id: String, change: (MindNode) -> MindNode): MindNode =
        if (root.id == id) change(root)
        else root.copy(children = root.children.map { update(it, id, change) })

    fun addChild(root: MindNode, parent: String, child: MindNode): MindNode =
        update(root, parent) { it.copy(children = it.children + child) }

    /** [sibling] right after [after]; the central idea has no siblings, so it gets a child. */
    fun addSibling(root: MindNode, after: String, sibling: MindNode): MindNode {
        val parent = find(root, after)?.parent ?: return addChild(root, root.id, sibling)
        return update(root, parent) { p ->
            val at = p.children.indexOfFirst { it.id == after }
            p.copy(children = p.children.toMutableList().apply { add(at + 1, sibling) })
        }
    }

    /** [root] without the idea [id] and the ideas under it; null when [id] is the central idea. */
    fun remove(root: MindNode, id: String): MindNode? {
        if (root.id == id) return null
        val parent = find(root, id)?.parent ?: return root
        return update(root, parent) { p -> p.copy(children = p.children.filterNot { it.id == id }) }
    }

    fun rename(root: MindNode, id: String, text: String): MindNode = update(root, id) { it.copy(text = text) }

    fun link(root: MindNode, id: String, note: String?): MindNode = update(root, id) { it.copy(note = note) }

    /** The idea one place earlier (-1) or later (+1) among its siblings. */
    fun move(root: MindNode, id: String, step: Int): MindNode {
        val parent = find(root, id)?.parent ?: return root
        return update(root, parent) { p ->
            val at = p.children.indexOfFirst { it.id == id }
            val to = at + step
            if (to !in p.children.indices) p
            else p.copy(children = p.children.toMutableList().apply { add(to, removeAt(at)) })
        }
    }

    /** The idea becomes the last child of the sibling before it (as Tab does in an outline). */
    fun indent(root: MindNode, id: String): MindNode {
        val parent = find(root, id)?.parent ?: return root
        val siblings = find(root, parent)!!.node.children
        val at = siblings.indexOfFirst { it.id == id }
        if (at <= 0) return root
        val node = siblings[at]
        val without = update(root, parent) { p -> p.copy(children = p.children.filterNot { it.id == id }) }
        return addChild(without, siblings[at - 1].id, node)
    }

    /** The idea moves out of its parent, to just after it. */
    fun outdent(root: MindNode, id: String): MindNode {
        val line = find(root, id) ?: return root
        val parent = find(root, line.parent)?.takeIf { it.parent != null } ?: return root
        val without = update(root, parent.node.id) { p -> p.copy(children = p.children.filterNot { it.id == id }) }
        return addSibling(without, parent.node.id, line.node)
    }

    /** How deep the ideas under [node] go, [node] itself being 0. */
    fun height(node: MindNode): Int = (node.children.maxOfOrNull { height(it) + 1 }) ?: 0
}
