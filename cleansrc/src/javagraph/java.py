"""What names of Java and its library mean by convention, where the table of the JDK does not help: the type of the object is unknown or of another
library."""

import re


def _table(text):
    """'A: x y; B: z' gives {'A': ('x', 'y'), 'B': ('z',)}."""
    return {name.strip(): tuple(values.split()) for name, values in (part.split(":", 1) for part in text.split(";") if part.strip())}


# Types to which a value of a primitive type is widened.
WIDER = _table("byte: short int long float double; short: int long float double; char: int long float double; int: long float double; "
               "long: float double; float: double; double:; boolean:")
BOXES = {"Byte": "byte", "Short": "short", "Character": "char", "Integer": "int", "Long": "long", "Float": "float", "Double": "double", "Boolean": "boolean"}
BOXED = {primitive: box for box, primitive in BOXES.items()}
# Types that no project class can extend, with all their supertypes.
FINAL = {"String": {"Object", "CharSequence", "Comparable", "Serializable"},
         **{b: {"Object", "Comparable", "Serializable"} | ({"Number"} if b not in ("Character", "Boolean") else set()) for b in BOXES}}
CONSTANT = re.compile(r"[A-Z][A-Z0-9]*_[A-Z0-9_]*|[A-Z][A-Z0-9]{4,}")

# Library types on which a call never enters a project class that only looks like the type.
COMMON = set("""
    String StringBuilder StringBuffer Integer Long Double Float Short Byte Boolean Character Object Class List ArrayList LinkedList Map HashMap TreeMap
    LinkedHashMap ConcurrentHashMap ConcurrentMap Set HashSet TreeSet LinkedHashSet Collection Collections Arrays Math System Thread Pattern Matcher
    BigDecimal BigInteger Calendar Date File int long double float short byte boolean char Assert Exception Throwable IOException RuntimeException
    AtomicInteger AtomicLong AtomicBoolean AtomicReference Optional Objects Method Field Constructor Entry Map.Entry
""".split())
IMMUTABLE = {"BigDecimal", "BigInteger", "Class", "Locale", "Pattern"}      # besides String and the boxes
JAVA_LANG = set("""Object Thread Exception RuntimeException Error Throwable Number Enum Record ClassLoader IllegalArgumentException IllegalStateException
    UnsupportedOperationException ThreadLocal InheritableThreadLocal SecurityManager""".split())

# Results of methods: (type, method) -> type, and by the name of the method alone.
RESULTS = {(kind, method): result for kind, groups in _table("""
    String: substring,trim,toLowerCase,toUpperCase,format,concat,replace,replaceAll,intern,valueOf,join,strip,repeat=String
            length,indexOf,lastIndexOf=int charAt=char contains,startsWith,endsWith,equalsIgnoreCase,matches=boolean toCharArray=char[] getBytes=byte[]
            split=String[];
    Character: toLowerCase,toUpperCase,toChars=char isDigit,isLetter,isWhitespace,isUpperCase,isLowerCase,isLetterOrDigit=boolean getNumericValue,digit=int;
    Integer: parseInt,compare,bitCount,signum=int toHexString,toBinaryString,toOctalString=String valueOf=Integer;
    Long: parseLong=long toHexString=String valueOf=Long compare=int;
    Double: parseDouble,longBitsToDouble=double valueOf=Double doubleToLongBits,doubleToRawLongBits=long isNaN,isInfinite=boolean compare=int;
    Float: parseFloat,intBitsToFloat=float floatToIntBits,floatToRawIntBits=int isNaN,isInfinite=boolean;
    Boolean: parseBoolean=boolean valueOf=Boolean;
    Class: getName,getSimpleName,getCanonicalName=String isArray,isInterface,isPrimitive,isAssignableFrom,isInstance,isEnum=boolean
           getSuperclass,getComponentType=Class getMethod,getDeclaredMethod=Method;
    MethodHandles: lookup,publicLookup,privateLookupIn=Lookup;
    Lookup: findStatic,findVirtual,findSpecial,findConstructor,bind,unreflect=MethodHandle;
    StringBuilder: length,indexOf=int charAt=char substring=String append,insert,reverse,delete,deleteCharAt=StringBuilder;
    StringBuffer: length,indexOf=int charAt=char substring=String append,insert,reverse,delete=StringBuffer;
    System: currentTimeMillis,nanoTime=long getProperty,getenv,lineSeparator=String identityHashCode=int;
    Thread: currentThread=Thread getName=String getId=long;
    List: size,indexOf=int contains,add,remove=boolean; Map: size=int containsKey,containsValue=boolean; Set: size=int contains,add,remove=boolean;
    Collection: size=int contains,add,remove=boolean; ArrayList: size,indexOf=int contains,add=boolean;
    File: length,lastModified=long getName,getPath,getAbsolutePath=String;
    Math: floor,ceil,sqrt,pow,log,log10,exp,sin,cos,tan,atan,atan2,asin,acos,rint,random=double;
    Field: getName=String getType=Class; Method: getName=String getReturnType=Class
""").items() for group in groups for methods, result in [group.split("=")] for method in methods.split(",")}
RESULTS_BY_NAME = {"toString": "String", "getClass": "Class", "hashCode": "int", "equals": "boolean", "compareTo": "int", "hasNext": "boolean",
                   "isEmpty": "boolean", "intValue": "int", "longValue": "long", "doubleValue": "double", "floatValue": "float",
                   "booleanValue": "boolean", "charValue": "char"}

# Methods of containers: the result holds the same elements, is one element, is a key, is made by the function in the argument.
SAME_ELEMENTS = set("""descendingSet tailSet headSet subSet subMap clone keys elements unordered sequential parallel iterator stream entrySet filter
    sorted entry
    subList listIterator descendingMap tailMap headMap parallelStream firstEntry lastEntry floorEntry distinct limit skip peek
    descendingIterator""".split())
SAME_ELEMENTS_TYPE = {"iterator": "Iterator", "descendingIterator": "Iterator", "listIterator": "ListIterator", "stream": "Stream", "parallelStream": "Stream",
                      "entrySet": "Set", "subList": "List", "keys": "Enumeration", "elements": "Enumeration", "firstEntry": "Entry", "lastEntry": "Entry",
                      "floorEntry": "Entry", "entry": "Entry"}
ONE_ELEMENT = set("""get next previous peek poll pop first last element getKey getValue take remove firstKey lastKey floorKey ceilingKey lowerKey higherKey
    pollFirst pollLast getFirst getLast peekFirst peekLast removeFirst removeLast floor ceiling higher lower getOrDefault computeIfAbsent computeIfPresent
    compute merge putIfAbsent put join call apply orElse orElseGet orElseThrow set getAndSet nextElement getNow elementAt firstElement lastElement
    getUnchecked load findFirst findAny min max newInstance cast getPlain getAcquire updateAndGet getAndUpdate invoke execute submit""".split())
ONE_KEY = set("keySet getKey firstKey lastKey floorKey ceilingKey lowerKey higherKey".split())
MADE_BY_FUNCTION = set("map flatMap mapToObj reduce thenApply thenCompose thenCombine handle supplyAsync transform".split())

# What a library method does with the objects it is given.
CHANGES_RECEIVER = ("add", "put", "set", "remove", "append", "push", "offer", "poll", "pop", "clear", "insert", "write", "incr", "decr", "compareAnd",
                    "getAnd", "accumulate", "update", "delete", "compute", "merge", "complete", "replace", "retain", "mark", "reset", "increment", "submit",
                    "register", "accept", "enqueue")                                                                      # beginnings of names
FILLS_ARGUMENT = set("""arraycopy read readFully addAll sort fill shuffle reverse copy drainTo getChars readFields mergeFrom putAll copyInto decode
    populate""".split())
MAKES_TEXT = set("append print println printf format valueOf join toString deepToString write concat insert".split())
CALLS_NOTHING = set("""size isEmpty length iterator entrySet keySet values getKey getValue clear charAt substring intValue getClass getName isInterface
    currentTimeMillis nanoTime arraycopy asList unmodifiableList emptyList requireNonNull""".split())
ITERABLE_METHODS = ("iterator", "size", "toArray", "entrySet", "get", "contains", "isEmpty", "keySet")

# Object streams: (method, number of parameters) that the library calls, and the library methods that do it.
STREAM_CALLBACKS = {"read": (("readObject", 1), ("readExternal", 1), ("readResolve", 0), ("readObjectNoData", 0), ("validateObject", 0)),
                    "write": (("writeObject", 1), ("writeExternal", 1), ("writeReplace", 0))}
STREAM_METHODS = {"readObject": "read", "readUnshared": "read", "defaultReadObject": "read", "writeObject": "write", "writeUnshared": "write",
                  "defaultWriteObject": "write"}
STREAM_HOOKS = {hook for hooks in STREAM_CALLBACKS.values() for hook in hooks}       # only an object stream calls them
STREAM_TYPES = {"ObjectInputStream", "ObjectInput", "ObjectOutputStream", "ObjectOutput"}
SERIALIZERS = {"MarshalledObject", "SealedObject", "SignedObject"}      # the constructor writes the object, get and getObject read it

# A framework finds these methods by their names, without a type.
SETTER = re.compile(r"set[A-Z].*")
ACCESSOR = re.compile(r"(get|set|is)[A-Z].*")
# Methods of an object that holds a function which do not run it, and methods that use the name of a class but create no object of it.
RUNS_NO_FUNCTION = set("equals hashCode toString getClass andThen compose negate and or reversed thenComparing identity".split())
USES_CLASS_NAME = set("getLogger getLog getResource getResourceAsStream isInstance isAssignableFrom cast asSubclass equals".split())
