import java.io.IOException;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;

// Chapter 16: a command-line program. java -cp out Summary expenses.csv --top 3
public class Summary {
    public static void main(String[] args) throws IOException {
        if (args.length == 0) {
            System.err.println("Usage: Summary <file.csv> [--top N]");
            System.exit(2);
        }
        int top = 3;
        if (args.length >= 3 && args[1].equals("--top")) {
            top = Integer.parseInt(args[2]);
        }
        try {
            Map<String, Double> totals = Expenses.readTotals(Path.of(args[0]));
            List<String> biggest = totals.entrySet().stream()
                    .sorted(Map.Entry.<String, Double>comparingByValue().reversed())
                    .limit(top)
                    .map(Map.Entry::getKey)
                    .toList();
            for (String category : biggest) {
                System.out.println(category + ": " + String.format("%.2f", totals.get(category)));
            }
        } catch (NoSuchFileException e) {
            System.err.println("File not found: " + args[0]);
            System.exit(1);
        }
    }
}
