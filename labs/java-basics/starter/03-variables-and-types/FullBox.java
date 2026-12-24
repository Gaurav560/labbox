// Chapter 3: what happens when a full int gets one more.
public class FullBox {
    public static void main(String[] args) {
        int most = 2147483647;
        int oneMore = most + 1;
        System.out.println(most + " + 1 = " + oneMore);
        System.out.println(Integer.toBinaryString(most));
        System.out.println(Integer.toBinaryString(oneMore));
    }
}
