import edu.stanford.nlp.process.WhitespaceTokenizer;
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.io.StringReader;
import java.nio.charset.StandardCharsets;
import java.util.stream.Collectors;

/** Echo the LX tokenizer output for each input sentence, retaining empty lines. */
public final class LxTokens {
    public static void main(String[] args) throws Exception {
        var input = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        var output = new BufferedWriter(new OutputStreamWriter(System.out, StandardCharsets.UTF_8));
        String line;
        while ((line = input.readLine()) != null) {
            var words = new WhitespaceTokenizer(new StringReader(line), false).tokenize();
            output.write(words.stream().map(w -> w.word()).collect(Collectors.joining(" ")));
            output.newLine();
        }
        output.flush();
    }
}
