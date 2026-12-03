package com.example.ci;

import static org.junit.Assert.assertEquals;

import org.junit.Test;

public class PlanSpecTest {
    @Test
    public void planHasTwoStages() {
        assertEquals(2, new PlanSpec().plan().getStages().size());
    }
}
