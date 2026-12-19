import java.awt.Font;
import java.io.ByteArrayOutputStream;
import java.io.NotSerializableException;
import java.io.ObjectOutputStream;
import java.lang.ref.SoftReference;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Optional;
import java.util.stream.Stream;

public class FactoryTypes {
    static void sample(String owner, String name, int arity, Object value) throws Exception {
        String failure = "-";
        try (var stream = new ObjectOutputStream(new ByteArrayOutputStream())) {
            stream.writeObject(value);
        } catch (NotSerializableException error) {
            failure = error.getMessage();
        }
        System.out.println(owner+" "+name+" "+arity+" "+value.getClass().getName()+" "+failure);
    }
    public static void main(String[] args) throws Exception {
        var font = new Font("Dialog", Font.PLAIN, 12);
        var map = new HashMap<>(font.getAttributes());
        var list = new ArrayList<>(List.of("x"));
        sample("Font","getAttributes",0,font.getAttributes());
        sample("HashMap","HashMap",1,map);
        sample("HashMap","keySet",0,map.keySet());
        sample("HashMap","entrySet",0,map.entrySet());
        sample("HashMap","values",0,map.values());
        sample("ArrayList","iterator",0,list.iterator());
        sample("ArrayList","subList",2,list.subList(0,1));
        sample("Arrays","asList",1,Arrays.asList("x"));
        sample("Collections","unmodifiableList",1,Collections.unmodifiableList(list));
        sample("Optional","of",1,Optional.of("x"));
        sample("ByteBuffer","allocate",1,ByteBuffer.allocate(4));
        sample("ByteBuffer","wrap",1,ByteBuffer.wrap(new byte[4]));
        sample("SoftReference","SoftReference",1,new SoftReference<>("x"));
        sample("Stream","of",1,Stream.of("x"));
    }
}
