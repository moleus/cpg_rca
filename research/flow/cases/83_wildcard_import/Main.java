import store.*;

public class Main {
    public static void main(String[] args) {
        Offsets offsets = new Offsets();
        offsets.commit();
        offsets.touch();
        System.out.println("last=" + offsets.last()); // LOG
    }
}
