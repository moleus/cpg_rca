use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
my $tab=index_by('results/contrast-score.csv',qw(group model arm));
my @arms=qw(base half full direct source call contrast);
for my $panel (
    [qw(transfer registered),228,75,76,69,69,71,71,67],
    [qw(disjoint registered),157,53,55,53,50,52,52,48],
    [qw(transfer initialized),228,63,65,64,60,61,61,57]
) {
    my ($g,$m,$n,@hit)=@$panel;
    is_deeply([map {$tab->{"$g/$m/$_"}{top10}} @arms],\@hit,"$g $m hits");
    is_deeply([map {$tab->{"$g/$m/$_"}{n}} @arms],[($n)x7],"$g $m denominators");
}
for my $g (qw(seventeenth eighteenth behavior)) {
    my %want=(seventeenth=>[10,4,4],eighteenth=>[4,2,1],behavior=>[10,1,2]);
    is_deeply([$tab->{"$g/registered/base"}{n},map {$tab->{"$g/registered/$_"}{top10}} qw(base contrast)],
        $want{$g},"development $g");
}
my $root="whole/results/contrast-transfer";
my @pred=rows("$root/receipts.csv");
my (%n,%lost,%won,%chosen,%projects);
my ($ranks,$entries)=(0,0);
for my $p (@pred) {
    $ranks+=$p->{pool};
    next unless $p->{model} eq 'registered' && $p->{arm} eq 'contrast';
    my @ids=split ' ',$p->{chosen};
    $n{scalar @ids}++;
    $entries+=$p->{entered};
    $chosen{"$p->{issue}/$_"}=1 for @ids;
}
for my $r (rows("$root/cases.csv")) {
    next unless $r->{model} eq 'registered';
    if ($r->{base}<=10 && $r->{contrast}>10) {
        $lost{$r->{issue}}=$r->{base};
        $projects{$r->{repo}}++;
    }
    $won{$r->{issue}}=1 if $r->{base}>10 && $r->{contrast}<=10;
}
my @edits=sort map {$_->{issue}} grep {$_->{model} eq 'registered' && $chosen{"$_->{issue}/$_->{id}"}} rows("$root/edits.csv");
is_deeply(\@edits,[qw(DRILL-3714 MARMOTTA-298)],"selected edits");
is_deeply(\%won,{},"no new hits");
is_deeply([sort {$a<=>$b} values %lost],[(9)x4,(10)x4],"boundary losses");
is(scalar keys %projects,7,"seven repositories all losing");
is($tab->{'transfer/registered/contrast'}{p_project},sprintf("%.9f",2/2**7),"two extreme signs");
is_deeply([@n{0..2},$entries],[1,38,189,390],"nomination sizes and entries");
for my $p (rows("whole/results/contrast-dev/receipts.csv")) {
    $ranks+=$p->{pool};
}
is($ranks,46243092,"all ranks");
done_testing();
