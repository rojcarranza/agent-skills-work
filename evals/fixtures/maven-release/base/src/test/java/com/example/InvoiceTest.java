package com.example;

import static org.junit.Assert.assertEquals;

import org.junit.Test;

public class InvoiceTest {
    @Test
    public void totalAddsLines() {
        assertEquals(30, new Invoice().total(10, 20));
    }
}
