use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
chdir "$FindBin::Bin/.." or die $!;
my $dir="whole/results/oodt-flow";
my $orig="whole/results/fifteenth";
my $graphs=index_by("$orig/graphs.csv",qw(issue view));
my $cases=index_by("$dir/eight.csv","issue");
my $targets=index_by("$orig/targets.tsv.gz",qw(issue method));
my $sites=index_by("$dir/sites.csv",qw(issue site));
my (%count,%chosen,%obs,%edited);
for my $s (values %$sites) {
    ++$count{$s->{issue}}{candidates};
}
for my $d (rows("$dir/decisions.csv")) {
    my $k=$d->{issue};
    die "repeat" if $obs{$k}{$d->{observation}}++;
    my %ids=map {$_=>1} split / /,$d->{literal_candidates};
    for my $id (keys %ids) { die "$k site $id" unless $sites->{"$k/$id"} }
    my @hits=split / /,$d->{with_level};
    for my $id (@hits) { die "$k filter" unless delete $ids{$id} }
    my $out=@hits>1?'ambiguous':@hits?'unique':keys(%ids)?'missing_level':'no_match';
    die "$k resolution" unless $d->{outcome} eq $out;
    ++$count{$k}{logs};
    ++$count{$k}{$out};
    ++$chosen{"$k/$hits[0]"} if @hits==1;
}
for my $key (keys %$sites) {
    my $s=$sites->{$key};
    die "site $key" unless $s->{chosen}==($chosen{$key}//0);
    ++$count{$s->{issue}}{selected_sites} if $s->{chosen};
}
for my $e (rows("$dir/edits.csv")) {
    my $k=$e->{issue};
    die "$k target" unless delete $targets->{"$k/$e->{method}"};
    die "$k id" if $edited{"$k/$e->{id}"}++;
    ++$count{$k}{edited};
    for my $field (qw(any_base any_augmented selected_base selected_augmented)) {
        my $d=$e->{$field};
        die "distance" unless $d=~/^(?:-1|[0-9]+)$/;
        next if $d<0;
        ++$count{$k}{$field};
        ++$count{$k}{$field."_24"} if $d<=24;
        my $looser=$field;
        if ($looser=~s/selected/any/) {
            die "selection $k" unless $e->{$looser}>=0 && $e->{$looser}<=$d && $count{$k}{selected_sites};
        }
        $looser=$field;
        if ($looser=~s/base/augmented/) {
            die "path loss $k" unless $e->{$looser}>=0 && $e->{$looser}<=$d;
        }
    }
}
my @meta=qw(parent manifest digest parsed methods nodes edges syntax diagnostics);
my @checks=qw(logs candidates unique ambiguous missing_level no_match selected_sites edited any_base any_base_24 any_augmented any_augmented_24 selected_base selected_base_24 selected_augmented selected_augmented_24);
my %total;
for my $a (rows("$orig/all-audit.csv")) {
    next unless $a->{strict};
    my $k=$a->{issue};
    my $c=delete $cases->{$k} or die $k;
    my $g=$graphs->{"$k/all"};
    is_deeply([@$c{@meta}],[@$g{@meta}],"$k frozen graph");
    my $n=delete $count{$k} or die "$k evidence";
    is_deeply([@$c{@checks}],[map {$n->{$_}//0} @checks],"$k reconstruction");
    die "$k coverage" unless $a->{gold}==$c->{edited} && $a->{logs}==$c->{candidates}
        && $a->{deep_receiver_targets}>=$c->{any_base};
    $total{$_}+=$c->{$_} for @checks;
    $total{with_stack_roots}+=$a->{deep_receiver_targets};
    $total{no_log_roots}+=$a->{deep_receiver_targets} unless $c->{candidates};
}
is_deeply([keys %$cases,keys %count],[],'all and only difficult reports');
is_deeply([@total{qw(logs unique ambiguous no_match edited with_stack_roots no_log_roots any_base any_augmented selected_base selected_augmented)}],
    [32,3,12,17,20,11,9,2,2,1,2],'frame and log roots, log roots, unique log roots');
is_deeply([@{$sites->{'OODT-7/82562'}}{qw(line level chosen)}],[106,'WARNING',1],'specific warning');
is_deeply([@{$sites->{'OODT-7/82544'}}{qw(line level chosen)}],[100,'INFO',0],'other log');

my (%w,%run,%original);
for my $s (rows("$dir/witness.csv")) {
    my $k=join '/',@$s{qw(experiment mask)};
    my $p=$w{$k}//=[];
    die "step $k" unless $s->{step}==1+@$p && $s->{source}=~/^\Q$s->{src}\E@/ && $s->{target}=~/^\Q$s->{dst}\E@/;
    die "disconnect $k" if @$p && $p->[-1]{target} ne $s->{source};
    if ($s->{edge}=~/^(list|array|buffer)$/) {
        die "write $k" unless $s->{variable}=~m{/local/} && length $s->{consumer} && $s->{write_end} <= $s->{read_start};
    }
    push @$p,$s;
}
for my $r (rows("$dir/ablations.csv")) {
    my $k=join '/',@$r{qw(experiment mask)};
    if ($r->{experiment}=~/^original_/) {
        die "original" unless $r->{steps}==-1 && $r->{sink}==82562 && $r->{mask}==0;
        ++$original{"$r->{start}/$r->{policy}"};
        next;
    }
    die "repeat $k" if $run{$k};
    $run{$k}=$r;
    my $p=$w{$k};
    if ($r->{steps}==-1) { die "$k unreported" if $p; next }
    die "end $k" unless $p && @$p==$r->{steps} && $p->[0]{src}==$r->{start} && $p->[-1]{dst}==$r->{sink};
}
is_deeply(\%original,{map {("$_/receiver"=>1,"$_/values"=>1)} 82270..82274},'five original starts');
is_deeply([sort keys %w],[sort grep {$run{$_}{steps}>0} keys %run],'one witness per positive result');
is_deeply([map {$run{"carriers/$_"}{steps}} 0..7],[(-1)x7,25],'all three families required in checked mode');
my $p=$w{'from_write/7'};
is_deeply([map {$_->{edge}} @$p],[qw(use argument use assign store load yield return list transform commons_replace_first commons_replace_first array argument use element buffer yield return transform transform transform logged_argument)],'step sequence');
is_deeply([map {$_->{dst}} @$p],[map {$_->{dst}} @{$w{'carriers/7'}}[2..24]],'same suffix from write');
like($p->[0]{source},qr{ExternConfigReader\.java:79/write/binPath$},'changed line');
like($p->[4]{target},qr{ExternalMetExtractorConfig\.java:38/instance/extractorBinPath$},'instance field');
like($p->[-1]{target},qr{ExternMetExtractor\.java:106/call/log$},'reported sink');
for my $pair (['from_write',108,108,82562],['allow_wrong_return',101,108,82562],['info_counterfactual',101,101,82544]) {
    my ($key,$entry,$exit,$sink)=@$pair;
    my $steps=$w{"$key/7"};
    my @io=map {$_->{site}=~m{ExternMetExtractor\.java:(\d+)/call/printCommandLine$}} @$steps;
    is_deeply([@io,$steps->[-1]{dst}],[$entry,$exit,$sink],"$key call and return");
}
is_deeply([map {$run{$_}{steps}} qw(no_library_summary/7 only_info_input/7 allow_formatter_bypass/3)],[-1,-1,20],'library assumption, call identity and bypass');
done_testing();
