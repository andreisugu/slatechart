package xyz.chaonius.webmap;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Comparator;
import java.util.concurrent.RejectedExecutionException;

/**
 * Regression test for chunk-unload saves racing with disk-writer shutdown.
 * Run with scripts/test-shutdown.sh.
 */
public final class BinaryTileManagerShutdownTest {
    private BinaryTileManagerShutdownTest() {
    }

    public static void main(String[] args) throws Exception {
        Path tempDir = Files.createTempDirectory("slatechart-shutdown-test");
        BinaryTileManager manager = null;
        try {
            ModConfig config = new ModConfig();
            config.tileCacheDir = tempDir.toString();
            manager = new BinaryTileManager(null, config);

            Method save = BinaryTileManager.class.getDeclaredMethod(
                    "saveChunkTile", String.class, int.class, int.class, byte[].class);
            save.setAccessible(true);

            byte[] initial = new byte[256];
            Arrays.fill(initial, (byte) 1);
            save.invoke(manager, "overworld", 1, 2, initial);

            // This models SERVER_STOPPING followed by a shutdown chunk-unload save.
            manager.stop();
            byte[] late = new byte[256];
            Arrays.fill(late, (byte) 2);
            try {
                save.invoke(manager, "overworld", 3, 4, late);
            } catch (InvocationTargetException e) {
                if (e.getCause() instanceof RejectedExecutionException) {
                    throw new AssertionError("Late chunk-unload save was rejected by the disk executor", e.getCause());
                }
                throw e;
            }

            manager.stop();
            Path initialFile = tempDir.resolve("overworld/1_2.vmap");
            Path lateFile = tempDir.resolve("overworld/3_4.vmap");
            if (!Files.exists(initialFile) || !Files.exists(lateFile)) {
                throw new AssertionError("Expected tile files were not flushed during shutdown");
            }
            if (!Arrays.equals(Files.readAllBytes(initialFile), initial)
                    || !Arrays.equals(Files.readAllBytes(lateFile), late)) {
                throw new AssertionError("Tile contents changed during shutdown flushing");
            }
            System.out.println("PASS: shutdown chunk-unload saves flush without RejectedExecutionException");
        } finally {
            if (manager != null) {
                manager.stop();
            }
            try (var paths = Files.walk(tempDir)) {
                paths.sorted(Comparator.reverseOrder()).forEach(path -> {
                    try {
                        Files.deleteIfExists(path);
                    } catch (IOException e) {
                        throw new UncheckedIOException(e);
                    }
                });
            }
        }
    }
}
