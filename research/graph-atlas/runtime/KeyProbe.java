package org.apache.hudi.keygen;

import java.io.*;
import java.util.*;
import org.apache.avro.generic.GenericRecord;
import org.apache.hudi.common.config.TypedProperties;

public class KeyProbe {
    static CustomKeyGenerator copy(CustomKeyGenerator g) throws Exception {
        var buffer = new ByteArrayOutputStream();
        try (var stream = new ObjectOutputStream(buffer)) {
            stream.writeObject(g);
        }
        try (var in = new ObjectInputStream(new ByteArrayInputStream(buffer.toByteArray()))) {
            return (CustomKeyGenerator) in.readObject();
        }
    }

    public static void main(String[] args) throws Exception {
        for (String mode : List.of("direct","roundtrip","twice","restore","erase","original")) {
            var p = new TypedProperties();
            p.setProperty("record", "id");
            p.setProperty("partition", "");
            var g = new CustomKeyGenerator(p);
            if (g.config != p) throw new AssertionError();
            var instance = switch (mode) {
                case "direct", "erase" -> g;
                case "original" -> { copy(g); yield g; }
                case "twice" -> copy(copy(g));
                default -> copy(g);
            };
            boolean missing = instance.config == null;
            boolean shared = instance.config == p;
            if (mode.equals("erase")) instance.config = null;
            if (mode.equals("restore")) instance.config = p;
            ObjectStreamClass descriptor = ObjectStreamClass.lookup(KeyGenerator.class);
            String status = "ok";
            var frames = new StringJoiner("/");
            try {
                var key = instance.getKey(new GenericRecord() {});
                if (!"id".equals(key.getRecordKey())) throw new AssertionError();
            } catch (NullPointerException ex) {
                status = "NPE";
                for (var f : ex.getStackTrace()) {
                    if (f.getClassName().equals(KeyProbe.class.getName())) break;
                    frames.add(f.getFileName() + "@" + f.getLineNumber());
                }
            }
            System.out.println(mode+"\t"+(descriptor.getField("config")!=null)+"\t"+missing+"\t"+shared+"\t"
                +(instance.config==null)+"\t"+status+"\t"+frames);
        }
    }
}
