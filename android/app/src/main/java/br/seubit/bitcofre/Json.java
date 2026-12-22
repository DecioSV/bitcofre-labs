package br.seubit.bitcofre;

import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * JSON mínimo, sem dependência externa, compatível com o formato do
 * BitCofre LABS (Linux/Python).
 *
 * Dois cuidados de compatibilidade:
 *  - números guardam o texto original (classe Num), para o cabeçalho
 *    recanonizado sair byte a byte igual ao do Python;
 *  - a escrita canônica (chaves ordenadas, separadores "," e ":",
 *    ensure_ascii=False) reproduz exatamente
 *    json.dumps(..., ensure_ascii=False, sort_keys=True,
 *               separators=(",", ":"))
 *    que o Linux usa como dados associados (AAD) do AES-GCM.
 */
final class Json {
    private Json() {}

    /** Número JSON preservando o texto original. */
    static final class Num {
        final String raw;
        Num(String raw) { this.raw = raw; }
        Num(long value) { this.raw = Long.toString(value); }
        long longValue() {
            try { return Long.parseLong(raw); }
            catch (NumberFormatException e) { return (long) Double.parseDouble(raw); }
        }
        boolean isIntegral() {
            return raw.indexOf('.') < 0 && raw.indexOf('e') < 0 && raw.indexOf('E') < 0;
        }
        public String toString() { return raw; }
    }

    static class ParseException extends Exception {
        ParseException(String msg) { super(msg); }
    }

    // ------------------------------------------------------------------
    // Leitura
    // ------------------------------------------------------------------

    static Object parse(String text) throws ParseException {
        Parser p = new Parser(text);
        p.skipWs();
        Object value = p.value();
        p.skipWs();
        if (!p.atEnd()) throw new ParseException("conteúdo extra após o JSON");
        return value;
    }

    private static final class Parser {
        private final String s;
        private int i;
        Parser(String s) { this.s = s == null ? "" : s; }
        boolean atEnd() { return i >= s.length(); }
        void skipWs() {
            while (i < s.length()) {
                char c = s.charAt(i);
                if (c == ' ' || c == '\t' || c == '\n' || c == '\r') i++;
                else break;
            }
        }
        private char peek() throws ParseException {
            if (atEnd()) throw new ParseException("fim inesperado");
            return s.charAt(i);
        }
        Object value() throws ParseException {
            char c = peek();
            if (c == '{') return object();
            if (c == '[') return array();
            if (c == '"') return string();
            if (c == 't') { literal("true"); return Boolean.TRUE; }
            if (c == 'f') { literal("false"); return Boolean.FALSE; }
            if (c == 'n') { literal("null"); return null; }
            return number();
        }
        private void literal(String word) throws ParseException {
            if (!s.startsWith(word, i)) throw new ParseException("literal inválido");
            i += word.length();
        }
        private Map<String, Object> object() throws ParseException {
            LinkedHashMap<String, Object> map = new LinkedHashMap<String, Object>();
            i++; // {
            skipWs();
            if (peek() == '}') { i++; return map; }
            while (true) {
                skipWs();
                if (peek() != '"') throw new ParseException("chave esperada");
                String key = string();
                skipWs();
                if (peek() != ':') throw new ParseException("':' esperado");
                i++;
                skipWs();
                map.put(key, value());
                skipWs();
                char c = peek();
                if (c == ',') { i++; continue; }
                if (c == '}') { i++; return map; }
                throw new ParseException("',' ou '}' esperado");
            }
        }
        private List<Object> array() throws ParseException {
            ArrayList<Object> list = new ArrayList<Object>();
            i++; // [
            skipWs();
            if (peek() == ']') { i++; return list; }
            while (true) {
                skipWs();
                list.add(value());
                skipWs();
                char c = peek();
                if (c == ',') { i++; continue; }
                if (c == ']') { i++; return list; }
                throw new ParseException("',' ou ']' esperado");
            }
        }
        private String string() throws ParseException {
            StringBuilder sb = new StringBuilder();
            i++; // aspas
            while (true) {
                if (atEnd()) throw new ParseException("texto sem fechar");
                char c = s.charAt(i++);
                if (c == '"') return sb.toString();
                if (c == '\\') {
                    if (atEnd()) throw new ParseException("escape incompleto");
                    char e = s.charAt(i++);
                    switch (e) {
                        case '"': sb.append('"'); break;
                        case '\\': sb.append('\\'); break;
                        case '/': sb.append('/'); break;
                        case 'b': sb.append('\b'); break;
                        case 'f': sb.append('\f'); break;
                        case 'n': sb.append('\n'); break;
                        case 'r': sb.append('\r'); break;
                        case 't': sb.append('\t'); break;
                        case 'u': {
                            if (i + 4 > s.length()) throw new ParseException("\\u incompleto");
                            int code;
                            try { code = Integer.parseInt(s.substring(i, i + 4), 16); }
                            catch (NumberFormatException ex) {
                                throw new ParseException("\\u inválido");
                            }
                            i += 4;
                            sb.append((char) code);
                            break;
                        }
                        default: throw new ParseException("escape inválido");
                    }
                } else if (c < 0x20) {
                    throw new ParseException("controle cru em texto");
                } else {
                    sb.append(c);
                }
            }
        }
        private Num number() throws ParseException {
            int start = i;
            if (i < s.length() && s.charAt(i) == '-') i++;
            while (i < s.length() && Character.isDigit(s.charAt(i))) i++;
            if (i < s.length() && s.charAt(i) == '.') {
                i++;
                while (i < s.length() && Character.isDigit(s.charAt(i))) i++;
            }
            if (i < s.length() && (s.charAt(i) == 'e' || s.charAt(i) == 'E')) {
                i++;
                if (i < s.length() && (s.charAt(i) == '+' || s.charAt(i) == '-')) i++;
                while (i < s.length() && Character.isDigit(s.charAt(i))) i++;
            }
            if (start == i) throw new ParseException("valor inválido");
            String raw = s.substring(start, i);
            try { Double.parseDouble(raw); }
            catch (NumberFormatException e) { throw new ParseException("número inválido"); }
            return new Num(raw);
        }
    }

    // ------------------------------------------------------------------
    // Escrita
    // ------------------------------------------------------------------

    /** Igual ao json.dumps(..., ensure_ascii=False, indent=2) do Python. */
    static String writePretty(Object value) {
        StringBuilder sb = new StringBuilder();
        write(sb, value, 0, false);
        return sb.toString();
    }

    /** Igual ao json.dumps(..., ensure_ascii=False, sort_keys=True,
     *  separators=(",", ":")) do Python — usado no AAD. */
    static String writeCanonical(Object value) {
        StringBuilder sb = new StringBuilder();
        write(sb, value, -1, true);
        return sb.toString();
    }

    private static void write(StringBuilder sb, Object value, int indent,
                              boolean canonical) {
        if (value == null) { sb.append("null"); return; }
        if (value instanceof String) { writeString(sb, (String) value); return; }
        if (value instanceof Num) { sb.append(((Num) value).raw); return; }
        if (value instanceof Number) { sb.append(value.toString()); return; }
        if (value instanceof Boolean) { sb.append(value.toString()); return; }
        if (value instanceof Map) {
            @SuppressWarnings("unchecked")
            Map<String, Object> map = (Map<String, Object>) value;
            List<String> keys = new ArrayList<String>(map.keySet());
            if (canonical) Collections.sort(keys);
            if (keys.isEmpty()) { sb.append("{}"); return; }
            sb.append('{');
            boolean first = true;
            for (String key : keys) {
                if (!first) sb.append(',');
                first = false;
                if (indent >= 0) { sb.append('\n'); spaces(sb, indent + 2); }
                writeString(sb, key);
                sb.append(':');
                if (indent >= 0) sb.append(' ');
                write(sb, map.get(key), indent >= 0 ? indent + 2 : -1, canonical);
            }
            if (indent >= 0) { sb.append('\n'); spaces(sb, indent); }
            sb.append('}');
            return;
        }
        if (value instanceof List) {
            List<?> list = (List<?>) value;
            if (list.isEmpty()) { sb.append("[]"); return; }
            sb.append('[');
            boolean first = true;
            for (Object item : list) {
                if (!first) sb.append(',');
                first = false;
                if (indent >= 0) { sb.append('\n'); spaces(sb, indent + 2); }
                write(sb, item, indent >= 0 ? indent + 2 : -1, canonical);
            }
            if (indent >= 0) { sb.append('\n'); spaces(sb, indent); }
            sb.append(']');
            return;
        }
        writeString(sb, String.valueOf(value));
    }

    private static void spaces(StringBuilder sb, int n) {
        for (int k = 0; k < n; k++) sb.append(' ');
    }

    /** Escapes iguais aos do Python com ensure_ascii=False. */
    private static void writeString(StringBuilder sb, String text) {
        sb.append('"');
        for (int k = 0; k < text.length(); k++) {
            char c = text.charAt(k);
            switch (c) {
                case '"': sb.append("\\\""); break;
                case '\\': sb.append("\\\\"); break;
                case '\b': sb.append("\\b"); break;
                case '\f': sb.append("\\f"); break;
                case '\n': sb.append("\\n"); break;
                case '\r': sb.append("\\r"); break;
                case '\t': sb.append("\\t"); break;
                default:
                    if (c < 0x20) {
                        sb.append(String.format("\\u%04x", (int) c));
                    } else {
                        sb.append(c);
                    }
            }
        }
        sb.append('"');
    }
}
