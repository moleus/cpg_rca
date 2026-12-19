use strict;
use warnings;
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use MapLifecycle qw(wrappers);

my $java=<<'END';
class Pool {
    private final Map<Key, Socket> byKey = new HashMap<>();
    void open(Key k) {
        this.byKey.put(k, new Socket());
    }
    void close(Box<Key> p) {
        if (byKey.containsKey(p)) {
            byKey.get(p).close();
            byKey.remove(p);
        }
    }
}
END
my $frames=[[3,5],[3,5]];
my $expected=[['close',6,'byKey','Key','Box','4','containsKey@7 get@8 remove@9']];
is_deeply([wrappers($java,$frames)],$expected,'deduplicated writes and ordered reads');
is_deeply([wrappers($java,[[6,11]])],[],'no writer in observed method');
is_deeply([wrappers($java,[])],[],'no observed methods');
for my $check (
    ['unwrap',qr/\(p\)/,'(p.getObject())'],
    ['actual key',qr/Box<Key>/,'Key'],
    ['different wrapper parameter',qr/Box<Key>/,'Box<Other>'],
    ['unrelated write',qr/this\.byKey/,'other'],
    ['other map',qr/ byKey =/,' other ='],
    ['comment',qr/this\.byKey/,'// this.byKey'],
    ['literal',qr/this\.byKey\.put\(k, new Socket\(\)\)/,'"this.byKey.put(k, new Socket())"'],
    ['block comment',qr/if .*?\n        \}/s,'/* byKey.remove(p); */'],
    ['ambiguous name',qr/class Pool \{/,'class Pool { Map<Key, Socket> byKey;'],
    ['broad key',qr/\bKey\b/,'Object'],
    ['separate method',qr/if .*?\n        \}/s,'} void another(Key p) { byKey.remove(p);']
) {
    my ($name,$pattern,$replacement)=@$check;
    my $copy=$java;
    $copy=~s/$pattern/$replacement/g or die $name;
    is_deeply([wrappers($copy,$frames)],[],$name);
}
done_testing;
