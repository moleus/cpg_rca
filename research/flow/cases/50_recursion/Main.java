public class Main {
    static int visits;

    public static void main(String[] args) {
        Dir root = new Dir(5, new Dir(7, new Dir(leafSize(), null)));
        visit();
        System.out.println("du=" + du(root)); // LOG
    }

    static int du(Dir dir) {
        if (dir == null) {
            return 0; // CAUSE: return 0 -> return 1
        }
        return dir.size + du(dir.child);
    }

    static int leafSize() {
        return 11; // CAUSE: 11 -> 13
    }

    static void visit() { // NOT
        visits++; // EDIT: visits++ -> visits--
    }
}

class Dir {
    final int size;
    final Dir child;

    Dir(int size, Dir child) {
        this.size = size;
        this.child = child;
    }
}
