// Chapter 16: who has which book? This program still knows it the next time it runs.
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

public class Loans {
    public static void main(String[] args) throws IOException {
        Path path = Path.of("loans.txt");
        List<String> lines = new ArrayList<>();
        if (Files.exists(path)) {
            lines.addAll(Files.readAllLines(path));
        }
        if (args.length == 2) {
            lines.add(args[0] + "," + args[1]);
        }
        Files.write(path, lines);

        for (String line : lines) {
            String[] parts = line.split(",");
            System.out.println(parts[0] + " has " + parts[1]);
        }
    }
}
