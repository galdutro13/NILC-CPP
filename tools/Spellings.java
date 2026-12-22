import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.TreeMap;

// Preserve exact lexical conversions from the same PTB release as the lexer.
class Spellings {
    public static void main(String[] args) throws Exception {
        Class<?> converter = Class.forName("edu.stanford.nlp.process.Americanize");
        TreeMap<String,String> entries = new TreeMap<>();
        for (String name : new String[]{"mapping", "timexMapping"}) {
            var field = converter.getDeclaredField(name);
            field.setAccessible(true);
            var words = (Map<?,?>)field.get(null);
            words.forEach((word, replacement) -> entries.put((String)word, (String)replacement));
        }
        try (var out = Files.newBufferedWriter(Path.of(args[0]), StandardCharsets.UTF_8)) {
            for (var entry : entries.entrySet())
                out.write(entry.getKey() + "\t" + entry.getValue() + "\n");
        }
    }
}
