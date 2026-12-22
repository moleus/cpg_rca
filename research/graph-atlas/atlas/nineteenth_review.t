use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min sum);
my $d='whole/results/nineteenth';
my @models=qw(initialized fusion registered field dispatch clause union isolated two mass_exact mass_wide mass_call mass_data mass_agreement);
my $families=index_by("$d/families.csv",qw(prefix family));
my $plan=index_by("results/next-projects.csv","prefix");
my $mask=index_by("$d/masks.csv","issue");
my $eligible=index_by("$d/eligibility.csv","issue");
my $streams=index_by("$d/streams.csv",qw(issue view));
my $graphs=index_by("$d/graphs.csv",qw(issue view));
my $pred=index_by("$d/predictions.csv",qw(issue model));
my $receipt=index_by("$d/ranks.csv",qw(issue model));
my $rank=index_by("$d/evaluation/ranks.csv",qw(issue model));
my $cases=index_by("$d/evaluation/cases.csv","issue");
my $edits=index_by("$d/evaluation/edits.csv",qw(issue id));
my $summary=index_by("$d/evaluation/summary.csv",qw(family group model));
my %overlap=map {%{index_by("results/nineteenth-".$_."overlap.csv","issue")}} ('','legacy-');
is(scalar keys %overlap,70);
is(scalar keys %$families,33);
is(scalar keys %$graphs,140);
is(scalar keys %$streams,140);
for my $t ($pred,$receipt,$rank) {is(scalar keys %$t,980)}
for my $t ($mask,$eligible,$cases) {is_deeply([sort keys %$t],[sort keys %overlap])}
my %labels;
for my $e (values %$edits) {
    my $k=$e->{issue};
    die "edit $k" unless exists $cases->{$k};
    push @{$labels{$k}},$e;
}
my %actual;
for my $k (sort keys %overlap) {
    my ($prefix)=split /-/,$k;
    my ($m,$e,$o,$c)=($mask->{$k},$eligible->{$k},$overlap{$k},$cases->{$k});
    my $clean=0+!(grep {length} @$o{qw(raw words source)});
    my $unique=0+!(grep {length} @$o{qw(within_raw within_words within_source)});
    my $primary=0+!!($clean && $e->{scope} eq 'remote' && $e->{strict} && !$e->{frame_gold});
    my $family=$prefix eq 'CAUSEWAY'?'legacy':$plan->{$prefix}{scope} eq 'separate'?'separate':'related';
    is($m->{family},$family,"$k family");
    is($e->{repo},$families->{"$prefix/$family"}{repo},"$k project");
    is_deeply([@$e{qw(clean primary unique)}],[$clean,$primary,$primary && $unique],"$k eligibility");
    my @cols=qw(strict frame_gold strict6 clean primary unique outside gold retrieved);
    is_deeply([@$m{@cols,'initialized'}],[@$e{@cols,'initialized'}],"$k mask");
    is_deeply([@$c{@cols,'family'}],[@$m{@cols,'family'}],"$k cohort");
    for my $view (qw(prior all)) {
        my @fields=qw(repo parent manifest parsed methods nodes edges digest version);
        is_deeply([@{$streams->{"$k/$view"}}{@fields}],[@{$graphs->{"$k/$view"}}{@fields}],"$k $view");
    }
    my $targets=$labels{$k}//[];
    is(scalar @$targets,$c->{mapped},"$k labels");
    for my $col (qw(deep_bothcall deep_receiver first_both first_frame first_log stack_only call_distance)) {
        my @pos=grep {$_>=0} map {$_->{$col}} @$targets;
        is($c->{$col},@pos ? min(@pos) : -1,"$k $col");
    }
    for my $model (@models) {
        my $key="$k/$model";
        my ($p,$s,$r)=map {$_->{$key}} ($pred,$receipt,$rank);
        is($p->{pool},$c->{pool},"$key pool");
        is($p->{candidate_order},$pred->{"$k/initialized"}{candidate_order},"$key order");
        ok(!(grep {!/^[a-f0-9]{64}$/} @$p{qw(candidate_order scores)},$s->{ranks}),"$key hashes");
        my %ids=map {$_=>1} split / /,$s->{top10};
        my $n=$p->{ahead}+$p->{tied};
        is(scalar keys %ids,$n<=10?$n:$p->{ahead},"$key boundary");
        ok($p->{ahead}<10 && ($n>=10 || $n==$p->{pool}),"$key cutoff");
        my $best=@$targets ? min(map {$_->{$model}} @$targets) : 0;
        is_deeply([@$r{qw(rank top10)},$c->{$model}],[$best,0+!!($best && $best<=10),$best],"$key rank");
        is($r->{ahead}+$r->{tied},$best,"$key tie") if $best;
        for my $t (@$targets) {
            my $pos=$t->{$model};
            die "$key invalid" unless $pos>0 && $pos<=$c->{pool} && !!$ids{$t->{id}}==($pos<=10);
        }
        next unless $primary;
        my $a=($actual{"$m->{family}/primary/$model"}//={});
        $a->{reports}++;
        $a->{projects}{$c->{repo}}=1;
        $a->{hits}+=$r->{top10};
    }
}
for my $key (sort keys %actual) {
    my $a=$actual{$key};
    is_deeply([@{$summary->{$key}}{qw(reports repos hits need)}],
        [$a->{reports},scalar keys(%{$a->{projects}}),$a->{hits},int((4*$a->{reports}+4)/5)],$key);
}
is(scalar keys %actual,28);
is_deeply([@{$summary->{'separate/primary/mass_agreement'}}{qw(reports repos need)}],[6,5,5]);
done_testing();
