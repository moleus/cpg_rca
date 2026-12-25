import java.util.List;

public class Main {
    public static void main(String[] args) {
        for (Order item : List.of(new Order())) {
            item.touch();
        }
        int sum = 0;
        for (Payment item : List.of(new Payment())) {
            sum += item.amount();
        }
        System.out.println("sum=" + sum); // LOG
    }
}

class Order {
    int seen;

    void touch() {
        seen++;
    }

    int amount() { // NOT
        return 7; // EDIT: 7 -> 9
    }
}

class Payment {
    int amount() {
        return 5; // CAUSE: 5 -> 6
    }
}
