package com.shop.check;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.stream.Collectors;

import com.shop.stock.OrderService;
import com.shop.stock.OutOfStockException;
import com.shop.stock.PaymentDeclinedException;
import com.shop.stock.StockItem;
import com.shop.stock.StockRepository;
import org.aspectj.lang.annotation.Aspect;
import org.junit.jupiter.api.Test;
import org.springframework.aop.support.AopUtils;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ApplicationContext;
import org.springframework.test.util.AopTestUtils;

@SpringBootTest
@AutoConfigureMockMvc
class Ch15Check {
    @Autowired
    OrderService orders;
    @Autowired
    StockRepository stock;
    @Autowired
    ApplicationContext app;

    private interface Order {
        void at(OrderService service) throws Exception;
    }

    /**
     * The chapter also lets the learner write an aspect, and that stands in front of the service. When the method itself
     * still throws, but its caller hears nothing, the aspect is what keeps the exception to itself: say so.
     */
    private boolean aspectInTheWay(String task, String method, Class<? extends Exception> expected, Order order) {
        String aspects = app.getBeansWithAnnotation(Aspect.class).values().stream().map(a -> AopUtils.getTargetClass(a).getSimpleName())
                .sorted().collect(Collectors.joining(" and "));
        if (aspects.isEmpty()) {
            return false;
        }
        try {
            order.at(AopTestUtils.getUltimateTargetObject(orders));
            return false;
        } catch (Exception e) {
            if (!expected.isInstance(e)) {
                return false;
            }
            R.fail(task, method + " itself refuses this order, but its caller hears nothing of that: " + aspects + " stands in front of it. An aspect must run the method with call.proceed(), return what it gives back, and let its exceptions through.");
            return true;
        }
    }

    int qty(String sku) {
        return stock.findById(sku).orElseThrow().getQuantity();
    }

    void set(String sku, int quantity) {
        stock.saveAndFlush(new StockItem(sku, quantity));
    }

    @Test
    void placeOrderAtomic() {
        R.task("place_order_atomic", () -> {
            set("KUL-1", 10);
            set("SAM-1", 1);
            Map<String, Integer> items = new LinkedHashMap<>();
            items.put("KUL-1", 2);   // in stock
            items.put("SAM-1", 5);   // only 1 left: fails after the kulfi was taken
            boolean refused = false;
            try {
                orders.placeOrder(items);
            } catch (RuntimeException expected) {
                refused = true;      // OutOfStockException
            }
            int after = qty("KUL-1");
            set("KUL-1", 10);
            if (!refused && aspectInTheWay("place_order_atomic", "placeOrder", OutOfStockException.class, o -> o.placeOrder(items))) {
                return;
            }
            set("KUL-1", 10);
            if (after != 10) {
                R.fail("place_order_atomic", "The samosas ran out, yet 2 kulfis were still taken off the stock: each save committed on its own. Run placeOrder in one transaction.", "KUL-1: 10", "KUL-1: " + after);
                return;
            }
            if (!refused) {
                R.fail("place_order_atomic", "We ordered 5 samosas, and only 1 was left, but placeOrder ended without an exception. The caller must still hear that the order failed.", "OutOfStockException", "no exception");
                return;
            }
            orders.placeOrder(Map.of("KUL-1", 3));
            int sold = qty("KUL-1");
            set("KUL-1", 10);
            if (sold != 7) {
                R.fail("place_order_atomic", "A failed order leaves the stock alone, but now a good order does too: we ordered 3 of 10 kulfis, and the stock should be 7.", "KUL-1: 7", "KUL-1: " + sold);
            } else {
                R.pass("place_order_atomic", "@Transactional: when the samosas ran out, the kulfi that had already been taken went back too. All or nothing.");
            }
        });
    }

    @Test
    void rollbackChecked() {
        R.task("rollback_checked", () -> {
            set("CUS-1", 5);
            boolean declined = false;
            try {
                orders.placePaidOrder(Map.of("CUS-1", 1), "DECLINE-4242");
            } catch (Exception expected) {
                declined = expected instanceof PaymentDeclinedException;
            }
            int after = qty("CUS-1");
            set("CUS-1", 5);
            if (!declined && aspectInTheWay("rollback_checked", "placePaidOrder", PaymentDeclinedException.class, o -> o.placePaidOrder(Map.of("CUS-1", 1), "DECLINE-4242"))) {
                return;
            }
            set("CUS-1", 5);
            if (after != 5) {
                R.fail("rollback_checked", "The card was declined, but the custard stayed taken: a checked exception commits by default. Tell the annotation that PaymentDeclinedException rolls back.", "CUS-1: 5", "CUS-1: " + after);
                return;
            }
            if (!declined) {
                R.fail("rollback_checked", "The card was declined, but placePaidOrder did not end with a PaymentDeclinedException. The caller must still hear about it.");
                return;
            }
            if (RuntimeException.class.isAssignableFrom(PaymentDeclinedException.class)) {
                R.fail("rollback_checked", "The stock is safe, because PaymentDeclinedException is a RuntimeException now. But this task is about checked exceptions, which you cannot always change: let it extend Exception again, and tell the annotation on placePaidOrder about it.");
                return;
            }
            orders.placePaidOrder(Map.of("CUS-1", 1), "4111");
            int sold = qty("CUS-1");
            set("CUS-1", 5);
            if (sold != 4) {
                R.fail("rollback_checked", "A declined card leaves the stock alone, but now a good card does too: we bought 1 of 5 custards with card 4111, and the stock should be 4.", "CUS-1: 4", "CUS-1: " + sold);
            } else {
                R.pass("rollback_checked", "A declined card now undoes the whole order: the transaction rolls back for this checked exception too, not only for unchecked ones.");
            }
        });
    }
}
