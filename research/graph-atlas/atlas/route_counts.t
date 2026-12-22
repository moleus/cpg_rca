use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my $d='whole/results/routes';
my $inventory=index_by("$d/inventory.csv",'issue');
my $candidates=index_by("$d/candidates.csv",'issue');
is_deeply([sort keys %$inventory],[sort keys %$candidates],'same panel');
is(scalar keys %$inventory,238,'panel size');
my ($paths,$declarations,$pool)=(0,0,0);
for my $k (sort keys %$inventory) {
    my $g=$inventory->{$k};
    my $c=$candidates->{$k};
    die $k unless $c->{wave} eq $g->{wave} && $g->{methods}+$c->{unmatched}==$c->{pool};
    $paths+=$g->{paths};
    $declarations+=$g->{methods};
    $pool+=$c->{pool};
}
is_deeply([$paths,$declarations,$pool],[312453,3243863,3243922],'full input');
my $scores=index_by("$d/scores.csv",qw(issue model arm));
is(scalar keys %$scores,8092,'receipts');
my @data=rows("$d/cases.csv");
my %sums;
my %arms=map {$_->{arm}=>1} values %$scores;
is(scalar keys %arms,17,'including base');
for my $r (@data) {
    my ($k,$model)=@$r{qw(issue model)};
    my $g=$inventory->{$k};
    die $k unless $g->{wave} eq $r->{wave};
    my @groups=$r->{wave} eq 'seventeenth' ?
        ($r->{view} eq 'behavior'?'behavior':'development') : ($r->{overlap}?'transfer':('transfer','no_archive'));
    for my $arm (keys %arms) {
        my $receipt=$scores->{"$k/$model/$arm"};
        die "$k $arm" unless $receipt->{ahead}<10 && $receipt->{ahead}+$receipt->{tied}>=10 &&
            $receipt->{scores}=~/^[a-f0-9]{64}$/ && $r->{$arm}>=0 && $r->{$arm}<=$candidates->{$k}{pool};
        my ($old,$new)=map {$_>0 && $_<=10} @$r{'base',$arm};
        for my $group (@groups) {
            my $p=($sums{"reports/$group/$model/$arm"}//=[0,0,0,0]);
            ++$p->[0];
            ++$p->[1] if $new;
            ++$p->[2] if !$old && $new;
            ++$p->[3] if $old && !$new;
        }
    }
}
my $summary=index_by("$d/summary.csv",qw(unit group model arm));
for my $key (sort keys %sums) {
    is_deeply($sums{$key},[map {0+$_} @{$summary->{$key}}{qw(n top10 wins losses)}],$key);
}
is(scalar keys %sums,136,'all comparisons');
is_deeply($sums{'reports/transfer/registered/combined'},[228,72,0,3],'negative transfer');
my @branches=grep {$_->{issue} eq 'FOP-3129' && $_->{step}==53} rows('whole/results/route18/branches.csv');
is_deeply([sort {$a<=>$b} map {$_->{line}} @branches],[557,567,606,704],'four argument sites');
is_deeply([map {$_->{line}} grep {$_->{selected}} @branches],[704],'first witness');
my %inside=map {$_->{node}=>$_->{line}} grep {$_->{issue} eq 'FOP-3129' && $_->{depth}==53 &&
    $_->{change} eq 'inside' && !$_->{on_path}} rows('whole/results/route18/contact.csv');
is_deeply([map {$inside{$_->{node}}} grep {exists $inside{$_->{node}}} @branches],[567],'equally close edit contact');
done_testing;
