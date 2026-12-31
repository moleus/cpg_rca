import java.lang.annotation.*;
import java.util.function.BiFunction;

@Retention(RetentionPolicy.RUNTIME) @interface Wire {String value() default "";}
@Retention(RetentionPolicy.RUNTIME) @interface Bean {String value();}
@Retention(RetentionPolicy.RUNTIME) @interface Channel {String value();}
@Retention(RetentionPolicy.RUNTIME) @interface Action {String value();}
@Retention(RetentionPolicy.RUNTIME) @interface Profile {String value();}

// Support code is outside the ranked application methods.
class Ops {
    static BiFunction<String,String,String> route;
    static String observed;
    static String note(String message) {
        var f = StackWalker.getInstance().walk(s -> s.skip(1).findFirst().orElseThrow());
        if (observed != null) throw new IllegalStateException("Multiple terminal methods");
        observed = f.getClassName() + "#" + f.getMethodName();
        return message;
    }
    static void log(String message) {}
    static String read(String key) {return route.apply("setting",key);}
    static String open(String path) {return route.apply("asset",path);}
    static String send(String channel) {return route.apply("event",channel);}
    static String dispatch(String name) {return route.apply("registry",name);}
    static String normalize(String s) {return s.trim().toLowerCase(java.util.Locale.ROOT);}
}
