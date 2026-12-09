package com.dutrairs.zettelapp.core

import java.util.concurrent.Executor
import java.util.concurrent.PriorityBlockingQueue
import java.util.concurrent.ThreadPoolExecutor
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicLong

/**
 * The one thread every core call runs on, with two lanes: tasks given to an urgent [executor]
 * run before the others still waiting, and within a lane tasks run in the order they came.
 * The task running now is never interrupted.
 */
class PythonThread(name: String = "python") {
    private class Task(val urgent: Boolean, val order: Long, val body: Runnable) :
        Runnable, Comparable<Task> {
        override fun run() = body.run()

        override fun compareTo(other: Task): Int =
            compareValuesBy(this, other, { if (it.urgent) 0 else 1 }, { it.order })
    }

    private val counter = AtomicLong()

    // Only execute() is used, which queues the Task itself, so the queue can compare them.
    private val pool = ThreadPoolExecutor(1, 1, 0L, TimeUnit.MILLISECONDS, PriorityBlockingQueue()) { r ->
        Thread(r, name).apply { isDaemon = true }
    }

    fun executor(urgent: Boolean) = Executor { pool.execute(Task(urgent, counter.incrementAndGet(), it)) }
}
