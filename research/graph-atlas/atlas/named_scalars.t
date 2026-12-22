use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum);
my $s=index_by("results/named-scalars.csv","issue");
my $c=index_by("results/target-families.csv","issue");
is_deeply [sort keys %$s],[sort keys %$c];
is $s->{'PIG-3552'}{minus_one},1;
is $s->{'PDFBOX-1595'}{zero},0;
for my $row ([all=>228,1951,396,69,30,15,5,12,10,14,53,120,76,166,139,95],
             [disjoint=>157,1420,225,47,17,10,1,8,7,12,35,85,53,109,87,67]) {
    my ($group,@expected)=@$row;
    my @a=grep {$group eq 'all' || $_->{overlap} eq $group} values %$s;
    my @got=(scalar @a);
    for my $field (qw(lines named_lines)) {
        push @got,sum map {$_->{$field}} @a;
    }
    for my $field (qw(keys repeated changed minus_one zero boolean null_value other_integer)) {
        push @got,scalar grep {$_->{$field}} @a;
    }
    my @u=(0)x5;
    for my $r (@a) {
        my $b=$c->{$r->{issue}};
        die if $b->{overlap} ne $r->{overlap} || $b->{wave} ne $r->{wave}
          || $r->{changed}>$r->{repeated} || $r->{repeated}>$r->{keys} || $r->{named_lines}>$r->{lines};
        my ($h,$v,$k,$m)=(@$b{qw(hit consistent)},@$r{qw(keys minus_one)});
        $u[0]++ if $h || $k;
        $u[1]++ if $h || $m;
        $u[2]++ if $h || $v || $k;
        $u[3]++ if $h || $v || $m;
        $u[4]++ if $h || $m || $r->{zero} || $r->{boolean} || $r->{null_value};
    }
    is_deeply [@got,@u],\@expected,$group;
}
if ($ENV{ARCHIVE_INPUTS}) {
    open my $f,'-|',$^X,"atlas/named_scalars.pl",$ENV{ARCHIVE_INPUTS} or die $!;
    open my $g,'<',"results/named-scalars.csv" or die $!;
    local $/;
    is scalar(<$f>),scalar(<$g>),"pinned observations";
    close $f or die "replay failed";
}
done_testing;
