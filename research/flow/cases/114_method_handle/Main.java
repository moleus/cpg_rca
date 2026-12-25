import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class Main {
    public static void main(String[] args) throws Throwable {
        MethodHandle handle = MethodHandles.lookup().findVirtual(Store.class, "capacity", MethodType.methodType(int.class));
        int capacity = (int) handle.invoke(new Store());
        System.out.println("capacity=" + capacity); // LOG
    }
}

class Store {
    int capacity() {
        return 64; // CAUSE: 64 -> 32
    }

    int used() { // NOT
        return 3; // EDIT: 3 -> 9
    }
}
