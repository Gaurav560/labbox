// Chapter 10: the library floor is made of shapes; add up their areas.

import java.util.List;

public class Shapes {
    // TODO (task total_area): the sum of all the areas, rounded to 2 decimals.
    public static double totalArea(List<Shape> shapes) {
        return 0;
    }

    public static void main(String[] args) {
        Shape reading = new Rect(8, 5);
        Shape round = new Circle(3);
        System.out.println("Reading room: " + reading.area());
        System.out.println("Round room: " + round.area());
        System.out.println("Library floor: " + totalArea(List.of(reading, round)) + " square metres");
    }
}
