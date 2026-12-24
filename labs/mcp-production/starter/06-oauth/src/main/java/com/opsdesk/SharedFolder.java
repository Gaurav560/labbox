package com.opsdesk;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.List;
import java.util.Optional;
import java.util.function.Supplier;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/**
 * What every copy of Opsdesk must agree on, in one folder they all read (opsdesk.shared-dir). In a real company this is a
 * database; for a few copies on one lab machine a folder is enough: a subfolder is a table, a file a row, a line a column.
 */
@Component
public class SharedFolder {

    private static final Object ONE_AT_A_TIME = new Object();

    private final Path root;

    public SharedFolder(@Value("${opsdesk.shared-dir}") String dir) {
        this.root = Path.of(dir);
    }

    /** The columns of one row, or empty when there is no such row. */
    public Optional<List<String>> read(String table, String row) {
        try {
            return Optional.of(Files.readAllLines(root.resolve(table).resolve(row)));
        } catch (NoSuchFileException e) {
            return Optional.empty();
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    /** Writes a row in one step: another copy reads the old columns or the new ones, never half of them. */
    public void write(String table, String row, List<String> columns) {
        try {
            Path folder = Files.createDirectories(root.resolve(table));
            Path fresh = Files.createTempFile(folder, "new-", ".tmp");
            Files.write(fresh, columns.stream().map(c -> c.replaceAll("\\R", " ")).toList());
            Files.move(fresh, folder.resolve(row), StandardCopyOption.ATOMIC_MOVE);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    /** Does the work while every other copy waits its turn, like a database transaction: compare and change in one step. */
    public <T> T alone(Supplier<T> work) {
        synchronized (ONE_AT_A_TIME) {
            try {
                Files.createDirectories(root);
                try (var file = FileChannel.open(root.resolve(".lock"), StandardOpenOption.CREATE, StandardOpenOption.WRITE);
                     var lock = file.lock()) {
                    return work.get();
                }
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        }
    }
}
