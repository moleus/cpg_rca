public class Main {
    public static void main(String[] args) {
        Block block = new Title();
        System.out.println("w=" + block.width()); // LOG
    }
}

interface Block {
    int width();
}

class AbstractBlock {
    public int width() {
        return 40; // CAUSE: 40 -> 41
    }
}

class Title extends AbstractBlock implements Block {
}

class Legend {
    public int width() { // NOT
        return 90; // EDIT: 90 -> 91
    }
}
