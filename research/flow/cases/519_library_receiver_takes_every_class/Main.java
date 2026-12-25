import java.util.AbstractMap;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;

public class Main {
    static final Logger LOG = new Logger();

    static <O, N> N count(Map<O, N> map, O item, N value) {
        return map.put(item, value);
    }

    public static void main(String[] args) {
        Keyed<Integer> keyed = new Keyed<>();
        LOG.info("previous " + count(keyed, new Key(), 1)); // LOG
    }
}

class Key {
}

class Keyed<V> extends AbstractMap<Key, V> {
    public V put(Key key, V value) {
        return null; // CAUSE: return null -> return value
    }

    public Set<Map.Entry<Key, V>> entrySet() {
        return new HashMap<Key, V>().entrySet();
    }
}

class Plain<K> extends AbstractMap<K, Object> {
    public Object put(K key, Object value) {
        return value;
    }

    public Set<Map.Entry<K, Object>> entrySet() {
        return new HashMap<K, Object>().entrySet();
    }
}

class Other {
    void put(Key key, Integer value) { // NOT
        value.toString(); // EDIT: value.toString() -> value.hashCode()
    }
}
