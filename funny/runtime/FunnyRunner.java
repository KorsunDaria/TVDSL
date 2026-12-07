import java.lang.reflect.*;
import java.util.*;

/**
 * Запуск функции из скомпилированного модуля Funny:
 *   java -cp DIR FunnyRunner Module function arg...
 * Аргументы: int — 42, массив — [1,2,3] (без пробелов).
 * Вывод: результат; кортеж — "(a, b)". Исключение: "EXCEPTION <класс>: <сообщение>", код выхода 2.
 * Имя рантайм-класса массива: -Dfunny.array=pkg.Name (по умолчанию ImmutableIntArray).
 */
public class FunnyRunner {
    static Class<?> arr;

    static Object parse(Class<?> t, String s) throws Exception {
        if (t == int.class) return Integer.parseInt(s);
        if (t == arr) {
            s = s.trim();
            if (s.startsWith("[")) s = s.substring(1, s.length() - 1);
            int[] xs = s.isEmpty() ? new int[0]
                : Arrays.stream(s.split(",")).map(String::trim).mapToInt(Integer::parseInt).toArray();
            return arr.getMethod("of", int[].class).invoke(null, (Object) xs);
        }
        throw new IllegalArgumentException("неподдерживаемый тип параметра " + t);
    }

    static String show(Object o) throws Exception {
        if (o == null) return "null";
        if (o instanceof int[]) {
            StringJoiner j = new StringJoiner(", ", "(", ")");
            for (int x : (int[]) o) j.add(Integer.toString(x));
            return j.toString();
        }
        if (o instanceof Object[]) {
            StringJoiner j = new StringJoiner(", ", "(", ")");
            for (Object x : (Object[]) o) j.add(show(x));
            return j.toString();
        }
        Class<?> c = o.getClass();
        if (c == Integer.class) return o.toString();
        if (c == arr) {                                           // официальный класс без toString: через length()/get()
            int n = (Integer) arr.getMethod("length").invoke(o);
            Method g = arr.getMethod("get", int.class);
            StringJoiner s = new StringJoiner(",", "[", "]");
            for (int i = 0; i < n; i++) s.add(g.invoke(o, i).toString());
            return s.toString();
        }
        StringJoiner j = new StringJoiner(", ", "(", ")");        // POJO-результат
        for (Field f : c.getDeclaredFields()) j.add(show(f.get(o)));
        return j.toString();
    }

    public static void main(String[] a) throws Exception {
        arr = Class.forName(System.getProperty("funny.array", "ImmutableIntArray"));
        Class<?> m = Class.forName(a[0]);
        Method target = null;
        for (Method x : m.getDeclaredMethods())
            if (x.getName().equals(a[1])) target = x;
        if (target == null) { System.err.println("нет функции " + a[1]); System.exit(3); }
        Class<?>[] pt = target.getParameterTypes();
        if (pt.length != a.length - 2) { System.err.println("ожидается аргументов: " + pt.length); System.exit(3); }
        Object[] args = new Object[pt.length];
        for (int i = 0; i < pt.length; i++) args[i] = parse(pt[i], a[i + 2]);
        try {
            System.out.println(show(target.invoke(null, args)));
        } catch (InvocationTargetException e) {
            Throwable t = e.getCause();
            System.out.println("EXCEPTION " + t.getClass().getName() + (t.getMessage() == null ? "" : ": " + t.getMessage()));
            System.exit(2);
        }
    }
}
