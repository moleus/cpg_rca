use strict;
use warnings FATAL => 'all';
use Test::More;
use File::Temp qw(tempdir);
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
use Digest::SHA qw(sha256_hex);

my $tmp=tempdir(CLEANUP=>1);
my @files=map {"$tmp/$_.csv"} qw(roots members summary links);
my @fh;
for my $file (@files) {
    open my $h,'>',$file or die;
    push @fh,$h;
}
my ($r,$m,$s,$l)=@fh;
print $r "wave,prefix,repo,pin,root\n";
print $m "prefix,repo,commits,earlier,peer,archive\n";
print $s "prefix,repo,commits,single,mentions,ambiguous,excluded,unique,repeated\n";
print $l "issue,repo,parent,fix,committed\n";
my @pins=rows('results/github59.csv');
my $root=(rows('results/twentysecond-roots.csv'))[0]{root};
my $line;
for my $i (0..$#pins) {
    my ($k,$repo,$id)=@{$pins[$i]}{qw(prefix repo revision)};
    my $sha=$i==0?$root:sprintf('%040x',$i==2?1:$i);
    my $peer=int($i==3);
    my $n=int($i==5);
    print $r "twentythird,$k,$repo,$id,$sha\n";
    print $m "$k,$repo,2,0,$peer,0\n";
    print $s "$k,$repo,2,1,$n,0,0,$n,0\n";
    if ($n) {
        $line="$k-91,$repo,$sha,$id,1488807381\n";
        print $l $line;
    }
}
for my $handle (@fh) {close $handle or die}
my @out=qx{$^X atlas/github_screen59.pl @files};
is($?,0,'screen');
is(scalar @out,19);
for my $i (0..$#pins) {
    chomp $out[$i+1];
    my @v=split /,/,$out[$i+1];
    is($v[0],$pins[$i]{prefix});
    is($v[11],int($i>3),'old root, two shared roots, peer');
    is($v[12],sha256_hex($i==5?$line:''),'digest');
}
open my $more,'>>',$files[-1] or die;
print $more $line;
close $more or die;
my $err=qx{$^X atlas/github_screen59.pl @files 2>&1};
ok($?!=0 && $err=~/$pins[5]{prefix}-91/,'duplicate link rejected');

my $adapter=qx{$^X atlas/metadata59.pl pins};
is($?,0);
like($adapter,qr/--filter=tree:0/);
unlike($adapter,qr/blob:none|\^\{tree\}/);
done_testing;
