package com.dutrairs.zettelapp.core

import org.junit.Assert.assertEquals
import org.junit.Test
import java.util.Collections
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

class PythonThreadTest {
    @Test
    fun urgentTasksGoAheadOfWaitingOnesButNotTheRunningOne() {
        val thread = PythonThread("test")
        val normal = thread.executor(urgent = false)
        val urgent = thread.executor(urgent = true)
        val ran = Collections.synchronizedList(mutableListOf<String>())
        val running = CountDownLatch(1)
        val release = CountDownLatch(1)
        val done = CountDownLatch(5)
        normal.execute {
            running.countDown()
            release.await()
            ran += "running"
            done.countDown()
        }
        running.await()
        normal.execute { ran += "list"; done.countDown() }
        normal.execute { ran += "details"; done.countDown() }
        urgent.execute { ran += "save 1"; done.countDown() }
        urgent.execute { ran += "save 2"; done.countDown() }
        release.countDown()
        done.await(5, TimeUnit.SECONDS)
        assertEquals(listOf("running", "save 1", "save 2", "list", "details"), ran)
    }

    @Test
    fun everyTaskRunsOnTheOneThread() {
        val thread = PythonThread("one")
        val names = Collections.synchronizedSet(mutableSetOf<String>())
        val done = CountDownLatch(20)
        repeat(20) { i ->
            thread.executor(urgent = i % 2 == 0).execute {
                names += Thread.currentThread().name
                done.countDown()
            }
        }
        done.await(5, TimeUnit.SECONDS)
        assertEquals(setOf("one"), names)
    }
}
