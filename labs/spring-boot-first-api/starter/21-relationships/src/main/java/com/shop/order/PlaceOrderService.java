package com.shop.order;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Turns an item from the cart (a row without an order) into an order. */
@Service
public class PlaceOrderService {

    private final OrderRepository orders;
    private final OrderItemRepository items;

    public PlaceOrderService(OrderRepository orders, OrderItemRepository items) {
        this.orders = orders;
        this.items = items;
    }

    @Transactional
    public OrderService.OrderSummary place(String customer, long itemId) {
        OrderItem item = items.findById(itemId).orElseThrow();
        CustomerOrder order = new CustomerOrder(customer);
        order.getItems().add(item);
        return OrderService.toSummary(orders.save(order));
    }
}
