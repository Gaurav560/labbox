#!/usr/bin/env bash
# The app did not start: is it the mapping of orders and items? Prints what is wrong in the learner's words, or nothing.
# $1: the copy of the learner's project, $2: the log
cd "$1/src/main/java/com/shop/order" 2>/dev/null || exit 0
# What stands above a field: its annotations, without comments, on one line.
above() { # file, field
  awk -v f="$2" '/^ *(\/\/|\*|\/\*)/ {next} /[;{}] *$/ {if ($0 ~ "[ >]" f " *(=|;)") {print t; exit} t = ""; next} {t = t " " $0}' "$1"
}
item=$(above OrderItem.java order); list=$(above CustomerOrder.java items)
column=$(printf '%s' "$item" | sed -nE 's/.*@JoinColumn\(.*name *= *"([^"]*)".*/\1/p')
if grep -q "Basic collection has element type 'com.shop.order.OrderItem'" "$2"; then
  if ! printf '%s' "$list" | grep -q "@OneToMany" && grep -q "@OneToMany" CustomerOrder.java; then
    echo "the app does not start: @OneToMany does not stand on the field items. JPA reads the annotations where @Id stands, and in this class that is the field, not the method. Move it above the field items, below the TODO."
  elif printf '%s' "$item" | grep -q "@ManyToOne"; then
    echo "the app does not start: OrderItem.order is mapped now, but the list in CustomerOrder is not. Hibernate still tries to put the items into a column. The list is the \"one\" side of the relationship."
  fi
elif grep -q "Could not determine recommended JdbcType for Java type 'com.shop.order.CustomerOrder'" "$2"; then
  echo "the app does not start: the list in CustomerOrder is mapped, but the field order in OrderItem is not. Hibernate still tries to put a whole order into one column. That field is the \"many\" side of the relationship."
elif grep -q "'com.shop.order.OrderItem.order' is not a collection and may not be a '@OneToMany'" "$2"; then
  echo "the app does not start: OrderItem.order holds one order, not a list, so @OneToMany and @ManyToMany cannot stand on it. Many items belong to one order: which of the two annotations of the lesson says that?"
elif grep -q 'Column "ORDER_ID" not found' "$2"; then
  if [ -n "$column" ] && [ "$column" != order_id ]; then echo "the app does not start: the foreign key column is called order_id (data.sql fills it), and your @JoinColumn calls it $column."
  else echo "the app does not start: the table order_item has no column order_id, and data.sql wants to fill it. That column comes from the field order in OrderItem, as soon as it is mapped as the \"many\" side."; fi
elif [ "$column" = id ] && grep -q "Column 'id' is duplicated in mapping for entity 'com.shop.order.OrderItem'" "$2"; then
  echo "the app does not start: @JoinColumn calls the foreign key column id, and that is the item's own primary key already. The column that holds the order is called order_id."
elif grep -q 'NULL not allowed for column "ORDER_ID"' "$2"; then
  echo "the app does not start: your mapping says that every item needs an order (nullable = false, or optional = false). Farah's kachori is still in her cart and has none, so the column order_id may be empty."
elif grep -q "ORDER_ITEM(ORDER_ID" "$2" && printf '%s' "$item" | grep -q "@OneToOne"; then
  echo "the app does not start: with @OneToOne each order may have one item only, and Asha's order has two. Many items belong to one order."
fi
