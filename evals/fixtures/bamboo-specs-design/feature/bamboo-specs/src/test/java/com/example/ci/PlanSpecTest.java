package com.example.ci;

import static org.junit.Assert.assertEquals;

import com.atlassian.bamboo.specs.api.util.EntityPropertiesBuilders;
import org.junit.Test;

public class PlanSpecTest {
    @Test
    public void planHasThreeStages() {
        assertEquals(3, EntityPropertiesBuilders.build(new PlanSpec().plan()).getStages().size());
    }
}
