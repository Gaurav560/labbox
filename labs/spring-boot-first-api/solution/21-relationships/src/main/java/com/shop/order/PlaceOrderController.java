package com.shop.order;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PlaceOrderController {

    private final PlaceOrderService service;

    public PlaceOrderController(PlaceOrderService service) {
        this.service = service;
    }

    @PostMapping("/orders")
    @ResponseStatus(HttpStatus.CREATED)
    public OrderService.OrderSummary place(@RequestParam String customer, @RequestParam long item) {
        return service.place(customer, item);
    }
}
