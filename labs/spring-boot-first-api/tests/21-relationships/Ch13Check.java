package com.shop.check;

import java.lang.reflect.Constructor;
import java.util.Arrays;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

import com.shop.order.CustomerOrder;
import com.shop.order.OrderItem;
import com.shop.order.OrderRepository;
import jakarta.persistence.CascadeType;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.OneToMany;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.data.jpa.repository.Query;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.test.web.servlet.MockMvc;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@SpringBootTest(properties = "spring.jpa.properties.hibernate.generate_statistics=true")
@AutoConfigureMockMvc
class Ch13Check {
    static final List<String> FIVE = List.of("Asha 2 9400", "Ravi 1 3000", "Meera 2 5600", "Kabir 1 8800", "Zoya 1 6000");

    @Autowired
    MockMvc mvc;
    @Autowired
    EntityManagerFactory emf;
    @Autowired
    OrderRepository orders;
    @Autowired
    JdbcTemplate jdbc;
    final JsonMapper json = new JsonMapper();

    @Test
    void orderItems() {
        R.task("order_items", () -> {
            var response = mvc.perform(get("/orders/1")).andReturn().getResponse();
            String body = response.getContentAsString();
            Map<?, ?> o = body.startsWith("{") ? json.readValue(body, Map.class) : Map.of();
            OneToMany one = CustomerOrder.class.getDeclaredField("items").getAnnotation(OneToMany.class);
            if (!Integer.valueOf(2).equals(o.get("items")) || !Integer.valueOf(9400).equals(o.get("totalPaise"))) {
                R.fail("order_items", "Order 1 should have its 2 items (2 kulfi, 3 samosas), totalling 9400 paise."
                        + (one != null && one.mappedBy().isEmpty() ? " The items list does not say which field of OrderItem maps it (mappedBy), so Hibernate looks in a new table, which is empty." : ""),
                        "{\"items\":2,\"totalPaise\":9400}", body.isEmpty() ? "status " + response.getStatus() : body);
            } else if (one == null || !one.mappedBy().equals("order")) {
                R.fail("order_items", "The items are found, but CustomerOrder.items is not mapped by the order field of OrderItem. That field owns the relationship; the list should only point to it with mappedBy.");
            } else {
                String problem = cascadeProblem();
                if (problem == null) problem = missingOperations(one);
                if (problem != null) {
                    R.fail("order_items", problem);
                } else {
                    R.pass("order_items", "@OneToMany and @ManyToOne map the order_id foreign key in both directions: order.getItems() just works.");
                }
            }
        });
    }

    /** Saving and deleting work: are all the other operations there as well? */
    private static String missingOperations(OneToMany one) {
        List<CascadeType> given = List.of(one.cascade());
        Set<CascadeType> missing = EnumSet.complementOf(EnumSet.of(CascadeType.ALL));
        missing.removeAll(given);
        return given.contains(CascadeType.ALL) || missing.isEmpty() ? null : "An item is saved and deleted with its order now, but the task asks for all operations. These are missing: "
                + missing.stream().map(Enum::name).collect(Collectors.joining(", ")) + ". One value of CascadeType stands for all of them.";
    }

    /** Saves an order with one item, then deletes the order: with all operations cascading, the item comes and goes with it. */
    private String cascadeProblem() throws Exception {
        Constructor<OrderItem> make = OrderItem.class.getDeclaredConstructor();
        make.setAccessible(true);
        CustomerOrder order = new CustomerOrder("Farah");
        OrderItem item = make.newInstance();
        ReflectionTestUtils.setField(item, "product", "Kachori");
        ReflectionTestUtils.setField(item, "quantity", 1);
        ReflectionTestUtils.setField(item, "pricePaise", 2200);
        ReflectionTestUtils.setField(item, "order", order);
        order.getItems().add(item);
        try {
            orders.save(order);
        } catch (RuntimeException e) {
            return "The mapping is right, but saving a new order together with its item failed. All operations on an order should cascade to its items.";
        }
        try {
            if (rows(order.getId()) != 1) {
                return "The mapping is right, but we saved a new order with one item, and the item was not saved with it. All operations on an order should cascade to its items.";
            }
            try {
                orders.deleteById(order.getId());
            } catch (RuntimeException e) {
                return "A new order is saved together with its item, but deleting that order failed, because its item was still there. All operations should cascade, not only saving.";
            }
            return rows(order.getId()) == 0 ? null : "We deleted an order, but its item is still in the order_item table. All operations should cascade, not only saving.";
        } finally {
            jdbc.update("delete from order_item where order_id = ?", order.getId());
            jdbc.update("delete from orders where id = ?", order.getId());
        }
    }

    private int rows(Long orderId) {
        return jdbc.queryForObject("select count(*) from order_item where order_id = ?", Integer.class, orderId);
    }

    @Test
    void fixNPlusOne() {
        R.task("fix_n_plus_one", () -> {
            Statistics stats = emf.unwrap(SessionFactory.class).getStatistics();
            stats.clear();
            List<String> five = summaries();
            long queries = stats.getPrepareStatementCount();
            stats.clear();
            jdbc.update("insert into orders (customer) values ('Farah')");
            List<String> six;
            long again;
            try {
                six = summaries();
                again = stats.getPrepareStatementCount();
            } finally {
                jdbc.update("delete from orders where customer = 'Farah'");
            }
            if (five == null || !(five.size() == 5 && five.containsAll(FIVE))) {
                R.fail("fix_n_plus_one", "GET /orders should still list all five orders, each once, with the number of its items and its total.", FIVE.toString(), String.valueOf(five));
            } else if (queries > 1) {
                R.fail("fix_n_plus_one", "GET /orders ran " + queries + " SQL queries" + (queries == 6 ? ": one for the orders, then one more per order for its items (N+1). " : ". ") + ownQuery(queries), "1 query", queries + " queries");
            } else if (queries == 0 || again == 0) {
                R.fail("fix_n_plus_one", "GET /orders ran no query through the repository, so it cannot know an order that came in a moment ago. Load the orders for each request, with one query in OrderRepository.", "1 query", "0 queries");
            } else if (six == null || six.size() != 6 || !six.contains("Farah 0 0")) {
                R.fail("fix_n_plus_one", "It is one query now. But we added an order by Farah that has no items yet, and GET /orders leaves it out. A plain join drops orders without items; the lesson shows the join that keeps them.", "6 orders, with \"Farah 0 0\"", six == null ? "an error" : six.size() + " orders: " + six);
            } else {
                R.pass("fix_n_plus_one", "One query instead of 6: every order came with its items in a single SELECT, and an order without items is still in the list." + forgottenEnd());
            }
        });
    }

    /** More than one query ran: is a query of the learner's own in OrderRepository, and what does it lack? */
    private static String ownQuery(long queries) {
        List<String> own = Arrays.stream(OrderRepository.class.getDeclaredMethods()).filter(m -> m.isAnnotationPresent(Query.class))
                .map(m -> m.getName() + " " + m.getAnnotation(Query.class).value().toLowerCase()).toList();
        for (String q : own) {
            String name = q.substring(0, q.indexOf(' '));
            if (q.contains("join fetch") && queries < 6) {
                return "Your query " + name + "() in OrderRepository brings the orders and their items already, and something else asks the database as well. One query is enough for this list.";
            }
            if (q.contains("join fetch")) {
                return "Your query " + name + "() in OrderRepository fetches the items, but it does not run here. Does OrderService.summaries() call it, in place of findAll()?";
            }
            if (q.contains(" join ")) {
                return "Your query " + name + "() joins the items, but it does not load them: one word is missing behind join.";
            }
        }
        return "Load the orders and their items together, in one query with a join fetch.";
    }

    /**
     * The step "set both ends" has no task of its own. Here we place an order as it does: when the item gets lost, a sentence
     * goes with the result. Empty when all is well, and for a project from before December 2026, which cannot place orders.
     */
    private String forgottenEnd() {
        Long item = null;
        Integer id = null;
        try {
            jdbc.update("insert into order_item (product, quantity, price_paise) values ('Kachori', 1, 2200)");
            item = jdbc.queryForObject("select max(id) from order_item", Long.class);
            var placed = mvc.perform(post("/orders").param("customer", "Farah").param("item", String.valueOf(item))).andReturn().getResponse();
            if (placed.getStatus() != 201) {
                return "";
            }
            id = (Integer) json.readValue(placed.getContentAsString(), Map.class).get("id");
            Object items = json.readValue(mvc.perform(get("/orders/" + id)).andReturn().getResponse().getContentAsString(), Map.class).get("items");
            return Integer.valueOf(1).equals(items) ? "" : " One thing is still open: we placed an order with one item (POST /orders) and asked for it again, and it had " + items
                    + " items. The item does not know its order, so its order_id stays empty. The step \"set both ends\" shows the method that sets both.";
        } catch (Exception e) {
            return " One thing is still open: placing an order (POST /orders) stops with an error: " + R.stopped(e);
        } finally {
            jdbc.update("delete from order_item where id = ?", item);
            jdbc.update("delete from orders where id = ?", id);
        }
    }

    /** GET /orders as short texts, "customer items total", or null when the answer is not a list. */
    private List<String> summaries() throws Exception {
        String body = mvc.perform(get("/orders")).andReturn().getResponse().getContentAsString();
        if (!body.startsWith("[")) {
            return null;
        }
        List<Map<String, Object>> list = json.readValue(body, new TypeReference<>() {});
        return list.stream().map(m -> m.get("customer") + " " + m.get("items") + " " + m.get("totalPaise")).toList();
    }
}
