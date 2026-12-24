package com.shop.receipts;

import java.util.List;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

/** Does the same as ReceiptController, but it takes the ReceiptPrinter in its constructor. */
@RestController
public class TrapController {

    private final ReceiptPrinter receipt;

    public TrapController(ReceiptPrinter receipt) {
        this.receipt = receipt;
    }

    @GetMapping("/trap/receipt/{item}")
    public List<String> receipt(@PathVariable String item) {
        receipt.add("1 x " + item);
        return receipt.lines();
    }
}
