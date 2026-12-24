INSERT INTO orders (customer) VALUES ('Asha');
INSERT INTO orders (customer) VALUES ('Ravi');
INSERT INTO orders (customer) VALUES ('Meera');
INSERT INTO orders (customer) VALUES ('Kabir');
INSERT INTO orders (customer) VALUES ('Zoya');
INSERT INTO order_item (product, quantity, price_paise, order_id) VALUES ('Mango kulfi', 2, 2000, 1);
INSERT INTO order_item (product, quantity, price_paise, order_id) VALUES ('Samosa', 3, 1800, 1);
INSERT INTO order_item (product, quantity, price_paise, order_id) VALUES ('Fruit custard', 1, 3000, 2);
INSERT INTO order_item (product, quantity, price_paise, order_id) VALUES ('Samosa', 2, 1800, 3);
INSERT INTO order_item (product, quantity, price_paise, order_id) VALUES ('Mango kulfi', 1, 2000, 3);
INSERT INTO order_item (product, quantity, price_paise, order_id) VALUES ('Kachori', 4, 2200, 4);
INSERT INTO order_item (product, quantity, price_paise, order_id) VALUES ('Fruit custard', 2, 3000, 5);

-- In Farah's cart: an item that belongs to no order yet (its order_id is empty).
INSERT INTO order_item (product, quantity, price_paise) VALUES ('Kachori', 1, 2200);

INSERT INTO food_label (calories) VALUES (180), (260), (310), (220);
INSERT INTO product (name, label_id) VALUES ('Mango kulfi', 1), ('Samosa', 2), ('Kachori', 3), ('Fruit custard', 4);
INSERT INTO tag (name) VALUES ('sweet'), ('fried'), ('cold');
INSERT INTO product_tag (product_id, tag_id) VALUES (1, 1), (1, 3), (2, 2), (3, 2), (4, 1), (4, 3);
