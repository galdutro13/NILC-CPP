import edu.stanford.nlp.process.WhitespaceTokenizer;
import java.io.StringReader;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;

/** Probe the pinned LX parser's tokenizer, not the host JDK's whitespace tables. */
public final class LxSpace {
    public static void main(String[] args) {
        var separators = new TreeSet<Integer>();
        int checked = 0;
        for (int cp = 0; cp <= Character.MAX_CODE_POINT; ++cp) {
            if (cp >= Character.MIN_SURROGATE && cp <= Character.MAX_SURROGATE) {
                continue;
            }
            String input = "a" + new String(Character.toChars(cp)) + "b";
            var words = new WhitespaceTokenizer(new StringReader(input), false).tokenize();
            var tokens = words.stream().map(word -> word.word()).toList();
            if (!tokens.equals(List.of(input))) {
                if (!tokens.equals(List.of("a", "b"))) {
                    throw new AssertionError("unexpected transformation for " + cp);
                }
                separators.add(cp);
                System.out.printf("U+%04X %d%n", cp, tokens.size());
            }
            ++checked;
        }
        var expected = Set.of(
            9, 10, 11, 12, 13, 32, 0x85, 0xA0, 0x1680, 0x180E,
            0x2002, 0x2003, 0x2004, 0x2005, 0x2006, 0x2007, 0x2008,
            0x2009, 0x200A, 0x200B, 0x2028, 0x2029, 0x202F, 0x205F,
            0x2060, 0x3000
        );
        if (checked != 1112064 || !separators.equals(expected)) {
            throw new AssertionError("unexpected scalar inventory");
        }
        System.out.println("checked " + checked);
    }
}
