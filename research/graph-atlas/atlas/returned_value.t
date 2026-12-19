use strict;
use warnings;
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use ReturnedValue qw(traces candidates mask stale);

my $site=<<'STACK';
Caused by: java.lang.NullPointerException
    at example.C.read(C.java:5)
    at example.C.run(C.java:10)
STACK
my @t=traces($site.$site);
is(scalar @t,1,'deduplicate repeated frames');
my ($a,$b)=@{$t[0]};
is_deeply($a,['example','C','read',5],'top frame');
is_deeply($b,['example','C','run',10],'caller');
is_deeply([traces("NullPointerException\n at other.B.run(C.java:5)")],[],'foreign stem');
is_deeply([traces("text\n".$site=~s/Exception/Exception in draft/r)],[],'no NPE heading');
my $src=<<'CODE';
package example;
class C {
  Object read(Object x) {
    // Fake value = fake();
    return x.toString();
  }
  Object run() {
    String fake = "value = fake();";
    Object value = load(key);
    return read(value);
  }
  Object load(String key) {
    Object old;
    old = cache.get(key);
    if (old == null) {
      synchronized (cache) {
        if (!cache.containsKey(key)) {
          old = fetch(key);
          if (store) { cache.put(key, old); }
        }
      }
    }
    return old;
  }
}
CODE
my @m=([3,6,'read','R',1,2],[7,11,'run','C',1,2],[12,24,'load','L',1,0]);
sub proposal { return [candidates($_[0],$_[1]//\@m,$a,$b)] }
is_deeply(proposal($src),[['L','argument',1]],'unobserved producer and stale local');
is_deeply(proposal($src=~s/\}\n      \}/} else { old = cache.get(key); }\n      }/r),[['L','argument',0]],'new branch restores stale value');
is_deeply(proposal($src=~s/containsKey\(key\)/containsKey(other)/r),[['L','argument',0]],'different key');
is_deeply(proposal($src=~s/return old;/old = cache.get(key); return old;/r),[['L','argument',0]],'later store');
is_deeply(proposal($src=~s/return x\./return load(key)./r),[['L','inline',1]],'same line');
is_deeply(proposal($src=~s/    \/\/ Fake.*$/    x = load(key);/mr),[['L','local',1]],'same frame');
is_deeply(proposal($src=~s/    String fake.*/    value = fetch(key);/r),[],'multiple definitions');
is_deeply(proposal($src=~s/read\(value\)/read(name)/r),[],'different actual');
is_deeply(proposal($src=~s/package example;/package another;/r),[],'different package');
is_deeply(proposal($src,[@m,$m[2]]),[],'overloaded producer');
is_deeply(proposal($src,[@m[0,1],[12,24,'load','L',1,1]]),[],'observed method');
is_deeply(proposal($src,[@m[0,1],[12,24,'load','L',0,0]]),[],'nonproduction');
done_testing();
