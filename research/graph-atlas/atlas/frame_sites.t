use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use FrameSites qw(sites match_site augment root_hash);
use AtlasTables qw(rows);
use Digest::SHA qw(sha256_hex);
my @p=sites(<<'TEXT');
at m@1/pkg.D.read(D.java:8)
 at pkg.D$A.go (D.java:9)
pkg.D.lambda$write$12(D.java:10)
at pkg.D$Inner.&lt;init&gt;(D.java:13)
at pkg.D.wo
rk(D.java:12)
TEXT
is_deeply([map {join('/',@$_{qw(path name line kind)})} @p],
    [qw(pkg/D.java/read/8/tight pkg/D.java/go/9/spaced pkg/D.java/write/10/bare
        pkg/D.java/Inner/13/tight pkg/D.java/work/12/tight)],'accepted shapes');
for my $skip ('pkg.D.read(F.java:8)','at pkg.D.read(D.java:0)','pkg.D.<clinit>(D.java:8)',
    'note pkg.D.read(D.java:8)','pkg.D$3.<init>(D.java:8)','at pkg.D.read(Native Method)',
    'at pkg.D.read(D.java:2147483648)','at pkg.D.read(D.java:8) text') {
    is(scalar sites($skip),0,$skip);
}
my $one='src/pkg/D.java:7-8 read';
my $two='src/pkg/D.java:9-11 go';
ok(match_site($p[0],$one),'inclusive');
for ('src/other/D.java:1-9 read','src/notpkg/D.java:1-9 read','pkg/D.java:3-7 read','pkg/D.java:7-9 go') {
    ok(!match_site($p[0],$_),$_);
}
my $old={anchors=>[$two],stack=>[$one],lines=>["D\tread\t8"]};
is(root_hash($old),sha256_hex('{"anchors": ["src/pkg/D.java:9-11 go"], "lines": ["D\tread\t8"], "stack": ["src/pkg/D.java:7-8 read"]}'),'root receipt');
my $points=[[1,1,'tight',8,$one],[2,2,'spaced',9,$two],[2,4,'bare',10,$two]];
my $new=augment($old,$points);
is_deeply($new,{%$old,stack=>[$one,$two]},'add once');
is_deeply($old->{stack},[$one],'unchanged input');
is_deeply(augment($new,$points),$new,'idempotent');
is_deeply(augment($old,[]),$old,'no evidence');
for my $bad ([[1,1,'tight',9,$one]],[reverse @$points],[[0,1,'tight',8,$one]]) {
    ok(!eval {augment($old,$bad);1},'bad projection');
}
my @rows=rows("results/frame-sites.csv");
my (%keys,@totals);
for my $r (@rows) {
    die $r->{issue} if $keys{$r->{issue}}++;
    my $frames=0;
    $frames+=$_ for @$r{qw(tight spaced bare absent ambiguous nonprod)};
    my @ids=split ' ',$r->{ids};
    die $r->{issue} unless $r->{frames}==$frames && $r->{resolved}==@ids &&
        $r->{sha256}=~/^[a-f0-9]{64}$/ && $r->{first}<=@ids && !!$r->{first}==!!$r->{direct};
    my $none=!$r->{anchors} && !$r->{stack};
    my @counts=(1,$r->{primary},$r->{frames},$r->{tight}+$r->{spaced}+$r->{bare},
        $r->{ambiguous},$r->{resolved},$none,$none && $r->{resolved}>0,$none && $r->{direct}>0,
        $r->{primary} && $r->{direct}>0,$r->{stack} && !$r->{resolved});
    $totals[$_]+=$counts[$_] for 0..$#counts;
}
is_deeply(\@totals,[234,25,3045,859,1,524,65,6,4,0,42],'frozen counts');
done_testing;
