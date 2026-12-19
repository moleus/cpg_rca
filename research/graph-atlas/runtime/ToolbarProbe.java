package org.apache.wicket.markup.repeater;

import java.util.*;
import org.apache.wicket.Component;
import org.apache.wicket.extensions.markup.html.repeater.data.table.AbstractToolbar;
import org.slf4j.LoggerFactory;

public final class ToolbarProbe extends AbstractRepeater {
    ToolbarProbe(String id, Component child, boolean dev) {
        super(id);
        children.add(child);
        development = dev;
    }

    protected void onPopulate() {}
    protected Iterator<? extends Component> renderIterator() { return iterator(); }

    static void attempt(int index, String mode, Component child, boolean dev) {
        LoggerFactory.message = null;
        LoggerFactory.frames = null;
        new ToolbarProbe("tools", child, dev).onBeforeRender();
        String id = child.getId();
        String msg = LoggerFactory.message;
        boolean warn = msg != null;
        if (warn && !msg.endsWith(" has a non-safe child id of " + id + ". Safe child ids must be composed of digits only.")) {
            throw new AssertionError(msg);
        }
        if (warn && Arrays.stream(LoggerFactory.frames).anyMatch(f -> f.getClassName().equals(AbstractToolbar.class.getName()))) {
            throw new AssertionError();
        }
        System.out.println(index + "\t" + mode + "\t" + dev + "\t" + id + "\t" + warn);
    }

    public static void main(String[] args) {
        var tools = new ArrayList<Component>();
        for (int i = 0; i < 3; i++) tools.add(new AbstractToolbar(null) {});
        for (int i : new int[]{2, 0, 1}) {
            for (boolean dev : new boolean[]{true, false}) {
                attempt(i, "toolbar", tools.get(i), dev);
                attempt(i, "digits", new Component("" + i), dev);
                attempt(i, "prefix", new Component("$toolbar$" + i), dev);
            }
        }
    }
}
