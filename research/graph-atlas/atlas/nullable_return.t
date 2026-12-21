use strict;
use warnings;
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use NullableReturn qw(propose);

my $text=<<'END';
package a;
class Reader {
  Object get(int n) {
    Object data = null;
    for (int i=0; i<n; i++) { if (i==1) { data = new Object(); } }
    return data;
  }
  Object other() { return null; }
  Object empty() { return new Object(); }
  void run() {
    Object a, b;
    if (fast) { a = empty(); }
    else { a = this.get(index.at(0)); }
    b = other();
    if (a.ok() && b.ok()) {}
  }
}
END
my $f=[qw(a Reader run 15)];
is_deeply([propose($text,$f)],[['empty',9,'other'],['get',3,'local'],['other',8,'direct']]);
is_deeply([propose($text,[qw(a Reader run 14)])],[]);
is_deeply([propose($text,[qw(b Reader run 15)])],[]);
is_deeply([propose($text,[qw(a Reader get 15)])],[]);
for my $s ('data = new Object();','if(data==null) throw new Error();','checkNotNull(data);') {
    (my $t=$text)=~s/return data;/$s return data;/;
    my @out=propose($t,$f);
    is($out[1][2],'other');
}
(my $over=$text)=~s/^}$/Object get() { return null; } }/m;
is_deeply([propose($over,$f)],[['empty',9,'other'],['other',8,'direct']]);
(my $comment=$text)=~s/b = other\(\);/\/\* b = other(); \*\//;
is_deeply([propose($comment,$f)],[['empty',9,'other'],['get',3,'local']]);
done_testing;
