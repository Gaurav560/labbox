// Chapter 7: does a card number look right? Ask with a pattern.
public class CardNumber {
    public static void main(String[] args) {
        String[] typed = {"LB-0042", "LB-42", "0042", "LB-0O42"};
        for (String card : typed) {
            System.out.println(card + " " + card.matches("LB-\\d{4}"));
        }
        System.out.println("98400 12-345".replaceAll("[^0-9]", ""));
    }
}
