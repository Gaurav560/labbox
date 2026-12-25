package com.shop.check;

import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import com.shop.stock.OrderService;
import com.shop.stock.OutOfStockException;
import com.shop.stock.PaymentDeclinedException;
import com.shop.stock.StockItem;
import com.shop.stock.StockRepository;
import jakarta.persistence.EntityManagerFactory;
import org.aspectj.lang.annotation.Aspect;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.junit.jupiter.api.Test;
import org.springframework.aop.support.AopUtils;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ApplicationContext;
import org.springframework.core.annotation.AnnotatedElementUtils;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.util.AopTestUtils;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.annotation.AnnotationTransactionAttributeSource;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.interceptor.TransactionAttribute;
import org.springframework.web.bind.annotation.RestController;

@SpringBootTest
@AutoConfigureMockMvc
class Ch15Check {
    @Autowired
    OrderService orders;
    @Autowired
    StockRepository stock;
    @Autowired
    ApplicationContext app;
    @Autowired
    JdbcTemplate jdbc;
    @Autowired
    EntityManagerFactory emf;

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

    private static boolean transactional(Method m) {
        return AnnotatedElementUtils.hasAnnotation(m, Transactional.class) || m.isAnnotationPresent(jakarta.transaction.Transactional.class);
    }

    private static boolean readOnly() {
        Method placeOrder = Arrays.stream(OrderService.class.getDeclaredMethods()).filter(x -> x.getName().equals("placeOrder")).findFirst().orElseThrow();
        TransactionAttribute rule = new AnnotationTransactionAttributeSource().getTransactionAttribute(placeOrder, OrderService.class);
        return rule != null && rule.isReadOnly();
    }

    /** What to do about a placeOrder without a transaction. The annotation may be there already, in a place where it does not help. */
    private String whereItBelongs() {
        Method placeOrder = Arrays.stream(OrderService.class.getDeclaredMethods()).filter(x -> x.getName().equals("placeOrder")).findFirst().orElseThrow();
        TransactionAttribute rule = new AnnotationTransactionAttributeSource().getTransactionAttribute(placeOrder, OrderService.class);
        if (rule != null && !rule.rollbackOn(new OutOfStockException("SAM-1"))) {
            return "placeOrder has a transaction now, but its annotation says that an OutOfStockException does not undo it. Take that setting out: an unchecked exception rolls back by itself.";
        }
        if (rule != null && List.of(TransactionDefinition.PROPAGATION_NEVER, TransactionDefinition.PROPAGATION_NOT_SUPPORTED, TransactionDefinition.PROPAGATION_SUPPORTS).contains(rule.getPropagationBehavior())) {
            return "placeOrder is marked, but the propagation in the annotation means that it runs without a transaction of its own. Leave that setting out.";
        }
        if (rule != null) {
            return "placeOrder has its transaction, but the OutOfStockException does not come out of the method: your code catches it. So for Spring all went well, and it commits. Let the exception go on to the caller.";
        }
        for (Method m : OrderService.class.getDeclaredMethods()) {
            if (transactional(m) && !m.getName().equals("placeOrder") && !m.getName().equals("placePaidOrder")) {
                return "@Transactional stands on " + m.getName() + ". But placeOrder calls that method inside the same class, and such a call goes past Spring's transaction. Put the annotation on placeOrder itself.";
            }
        }
        for (Object bean : app.getBeansWithAnnotation(RestController.class).values()) {
            Class<?> controller = AopUtils.getTargetClass(bean);
            for (Method m : controller.getDeclaredMethods()) {
                if (transactional(m)) {
                    return "@Transactional stands on " + m.getName() + " in " + controller.getSimpleName() + ". That method catches the exception, so a transaction around it ends normally and commits. Put the annotation on placeOrder in OrderService.";
                }
            }
        }
        return "Each save committed on its own. Run placeOrder in one transaction.";
    }

    /**
     * How many of 10 kulfis are left after an order for 2 kulfis and 2 samosas, when there is enough of both, but the
     * database refuses the second save. Looking at the stock first does not help here; only a transaction does.
     */
    private int kulfiAfterARefusedSave() {
        set("KUL-1", 10);
        set("SAM-1", 5);
        Map<String, Integer> items = new LinkedHashMap<>();
        items.put("KUL-1", 2);
        items.put("SAM-1", 2);
        jdbc.execute("ALTER TABLE stock_item ADD CONSTRAINT refused_by_the_check CHECK (sku <> 'SAM-1' OR quantity <> 3)");
        try {
            orders.placeOrder(items);
        } catch (RuntimeException expected) {
            // the refused save
        } finally {
            jdbc.execute("ALTER TABLE stock_item DROP CONSTRAINT refused_by_the_check");
        }
        int left = qty("KUL-1");
        set("KUL-1", 10);
        set("SAM-1", 1);
        return left;
    }

    /** Does the annotation on placePaidOrder say that a declined card rolls back? */
    private static boolean rollsBackWhenDeclined() {
        Method m = Arrays.stream(OrderService.class.getDeclaredMethods()).filter(x -> x.getName().equals("placePaidOrder")).findFirst().orElseThrow();
        TransactionAttribute rule = new AnnotationTransactionAttributeSource().getTransactionAttribute(m, OrderService.class);
        return rule != null && rule.rollbackOn(new PaymentDeclinedException("DECLINE-4242"));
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
                R.fail("place_order_atomic", "The samosas ran out, yet 2 kulfis were still taken off the stock. " + whereItBelongs(), "KUL-1: 10", "KUL-1: " + after);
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
                R.fail("place_order_atomic", "A failed order leaves the stock alone, but now a good order does too: we ordered 3 of 10 kulfis, and the stock should be 7." + (readOnly() ? " The annotation says readOnly = true, and such a transaction writes nothing. Take that setting out." : ""), "KUL-1: 7", "KUL-1: " + sold);
                return;
            }
            int left = kulfiAfterARefusedSave();
            if (left != 10) {
                R.fail("place_order_atomic", "When the samosas run out, no kulfi stays taken. But a save can fail for other reasons too: we ordered 2 kulfis and 2 samosas, with enough of both, and let the database refuse the second save. The 2 kulfis stayed taken. Only a transaction undoes the first save, whatever goes wrong after it. " + whereItBelongs(), "KUL-1: 10", "KUL-1: " + left);
            } else {
                R.pass("place_order_atomic", "One transaction: when the samosas ran out, the kulfi that had already been taken went back too. It also went back when we let the database refuse the second save. All or nothing.");
            }
        });
    }

    @Test
    void rollbackChecked() {
        R.task("rollback_checked", () -> {
            set("CUS-1", 5);
            Statistics stats = emf.unwrap(SessionFactory.class).getStatistics();
            stats.setStatisticsEnabled(true);
            stats.clear();
            boolean declined = false;
            try {
                orders.placePaidOrder(Map.of("CUS-1", 1), "DECLINE-4242");
            } catch (Exception expected) {
                declined = expected instanceof PaymentDeclinedException;
            }
            boolean stockWasRead = stats.getEntityLoadCount() > 0;
            stats.setStatisticsEnabled(false);
            int after = qty("CUS-1");
            set("CUS-1", 5);
            if (!declined && aspectInTheWay("rollback_checked", "placePaidOrder", PaymentDeclinedException.class, o -> o.placePaidOrder(Map.of("CUS-1", 1), "DECLINE-4242"))) {
                return;
            }
            set("CUS-1", 5);
            if (after != 5 && !declined) {
                R.fail("rollback_checked", "The card was declined, the custard stayed taken, and the caller heard nothing of it. Spring rolls back only when an exception comes out of the method: throw the PaymentDeclinedException again.", "CUS-1: 5, and a PaymentDeclinedException", "CUS-1: " + after + ", and no exception");
                return;
            }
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
            if (!stockWasRead && !rollsBackWhenDeclined()) {
                R.fail("rollback_checked", "The stock is safe, because your code looks at the card before it takes anything. But the surprise is still there: when PaymentDeclinedException comes after a change, the change is committed. Take the stock first again, as before, and tell the annotation on placePaidOrder about the exception.");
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
