package com.rawh00l.appnetblocker

import com.rawh00l.appnetblocker.data.UpdateChecker
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class UpdateCheckerTest {
    @Test
    fun versionComparisonWorks() {
        assertTrue(UpdateChecker.isNewer("2.1.0", "2.0.0"))
        assertTrue(UpdateChecker.isNewer("v2.0.1", "2.0.0"))
        assertFalse(UpdateChecker.isNewer("2.0.0", "2.0.0"))
        assertFalse(UpdateChecker.isNewer("1.9.9", "2.0.0"))
    }
}
