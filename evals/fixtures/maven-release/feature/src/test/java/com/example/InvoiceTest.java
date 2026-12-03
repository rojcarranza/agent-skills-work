package com.example;

import static org.junit.Assert.assertEquals;

import org.junit.Ignore;
import org.junit.Test;

public class InvoiceTest {
    @Ignore
    @Test
    public void totalAddsLines() {
        assertEquals(30, new Invoice().total(10, 20));
    }
}
