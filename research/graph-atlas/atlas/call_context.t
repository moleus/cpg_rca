use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
chdir "$FindBin::Bin/.." or die $!;
my $d='whole/results/call-context';
my $inventory=index_by('results/edge-inventory.csv',qw(wave group));
my $frozen=index_by('whole/results/fifteenth/graphs.csv',qw(issue view));
my $snapshots=index_by("$d/graphs.csv",'issue');
my $cells=index_by("$d/cells.csv",qw(issue group target caller));
my $locations=index_by("$d/contexts.csv",qw(issue context));
my $syntax=index_by("$d/syntax.csv",'issue');
my $edits=index_by('whole/results/oodt-flow/edits.csv',qw(issue id));
my (%targets,%seen,%counts,%sites,%owners,%totals);
for my $t (rows("$d/targets.csv")) {
    my $k=$t->{issue};
    my $id="$k/$t->{id}";
    my $e=delete $edits->{$id};
    die $id unless $e && $e->{method} eq $t->{method};
    die $id if $t->{explicit_absent} || $t->{other_visit_absent};
    ++$targets{$id};
    ++$targets{"$k/$t->{method}"};
    ++$owners{0+!!$t->{explicit_present}}{targets};
    ++$owners{0+!!$t->{explicit_present}}{reached} if $t->{receiver}>=0;
}
is_deeply($edits,{},'all registered edits');
is_deeply(\%owners,{0=>{targets=>6,reached=>1},1=>{targets=>14,reached=>10}},'an incoming method edge is neither necessary nor sufficient');
for my $r (rows("$d/sites.tsv.gz")) {
    my $k=$r->{issue};
    die "unknown $k" if !$snapshots->{$k} || $seen{"$k/$r->{site}"}++;
    die "direct contact" if $targets{"$k/$r->{target}"} || $targets{"$k/$r->{method}"} || $r->{edited};
    ++$sites{"$k/$r->{group}"};
    next if $r->{group} eq 'other_visit';
    my $key="$k/$r->{context}";
    die $key unless $locations->{$key};
    my $s=$counts{$key}//={};
    ++$s->{sites};
    ++$s->{targets} unless $s->{seen}{$r->{target}}++;
    $s->{deferred}+=$r->{in_lambda};
    $s->{$_}+=$r->{$_} for qw(arguments returns values_seen receiver_seen);
    ++$s->{with_transfer} if $r->{arguments} || $r->{returns};
}
my @fields=qw(sites targets edited_sites deferred arguments returns with_transfer values_seen receiver_seen);
for my $key (keys %$locations) {
    my $c=$locations->{$key};
    my $s=$counts{$key}//{};
    for my $field (@fields) {
        die "$key $field" unless $c->{$field}==($s->{$field}//0);
        $totals{$field}+=$c->{$field};
    }
    $totals{$c->{context}}+=$c->{sites};
}
is_deeply([@totals{qw(static_field instance_field static_block instance_block other deferred arguments returns with_transfer values_seen receiver_seen)}],
    [5656,372,150,2,0,43,10338,2799,5716,960,1173],'explicit sites and value transfers');
my @margins=qw(siteSource siteOther siteUncertain sourceCalls otherCalls uncertainCalls methodEdges);
for my $k (sort keys %$snapshots) {
    my $a=$inventory->{"fifteenth/$k"};
    my $g=$snapshots->{$k};
    my $orig=$frozen->{"$k/all"};
    for my $f (keys %$g) {
        next if $f eq 'repeated';
        die "$k $f" if $g->{$f} ne $orig->{$f};
    }
    my %m;
    for my $group (qw(explicit other_visit)) {
        for my $pair ([qw(source siteSource sourceCalls)],[qw(other_executable siteOther otherCalls)],[qw(uncertain siteUncertain uncertainCalls)]) {
            my ($target,$site,$visit)=@$pair;
            for my $caller (0,1) {
                my $c=delete $cells->{"$k/$group/$target/$caller"} or die "missing cell";
                my $n=$c->{visits};
                die $k unless $n=~/^[0-9]+$/;
                $m{$visit}+=$n;
                $m{$site}+=$n if $group eq 'explicit';
                next unless $target eq 'source';
                if ($caller) { $m{methodEdges}+=$n }
                else { die "$k $group" unless $n==($sites{"$k/$group"}//0) }
            }
        }
    }
    is_deeply([@m{@margins}],[@$a{@margins}],"$k call totals");
    my $s=delete $syntax->{$k};
    my $n=$sites{"$k/explicit"};
    ok($s->{agreed}==$n && $s->{sites}==$n && !$s->{missing} && !$s->{unparsed} &&
        $n>=$a->{explicit_min_est} && $n<=$a->{explicit_max_est} &&
        $n+$sites{"$k/other_visit"}==$a->{no_caller_est},"$k syntax check and prior bounds");
}
is_deeply([scalar(keys %$snapshots),scalar(keys %seen),scalar(keys %$cells),scalar(keys %$syntax)],[8,6868,0,0],'all 96 cells matched');
done_testing();
