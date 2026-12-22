use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum);
my $labels=index_by('results/strict-depth.csv','issue');
my $known=index_by('whole/results/pm-transfer/depth.csv',qw(issue id));
my @modes=qw(values receiver bothcall deep_values deep_receiver deep_bothcall);
my @columns=qw(parsed methods boundMethods varSyntax boundAccess unboundAccess siteSource siteOther siteUncertain unvisitedSites);
my @changes=qw(acquire lose retarget overlay_absent);
print join(',',qw(issue files methods variables invocations partitions method_gain method_loss main_gain main_loss overlap remaining),
    (map {("together_$_","separate_$_")} qw(boundMethods boundAccess unboundAccess siteSource siteUncertain unvisitedSites)),
    @changes,qw(edits changed_edits changed_values changed_calls gained_edits lost_edits)),"\n";
for my $name (@ARGV?@ARGV:qw(synapse jdo)) {
    my $wave={synapse=>'eleventh',jdo=>'thirteenth'}->{$name} or die $name;
    my $dir="whole/results/$name-scope";
    my $ref=index_by("whole/results/$wave/graphs.csv",qw(issue view));
    my $graphs=index_by("$dir/graphs.csv",qw(issue scope));
    my $scores=index_by("$dir/edits.csv",qw(issue id));
    my @sites=rows("$dir/sites.csv");
    my $cases=index_by("$dir/coverage.csv",'issue');
    die "panel" unless keys(%$cases)==($name eq 'synapse'?5:1);
    for my $k (sort keys %$cases) {
        my $c=$cases->{$k};
        my $orig=$ref->{"$k/all"};
        my $one=$graphs->{"$k/together"};
        my @p=grep {$_->{issue} eq $k && $_->{scope} ne 'together'} values %$graphs;
        my %parts=map {my $f=$_; $f=>sum(map {$_->{$f}} @p)} @columns;
        die "reference $k" unless $orig->{digest} eq $c->{original_digest} && $orig->{roots_sha256} eq $c->{roots}
            && $c->{parts}==@p && $c->{sources}==$one->{sourceInvocations}
            && $one->{parsed}==$c->{files} && $one->{methods}==$c->{declarations};
        die "group $k" if grep {$parts{$_}!=$one->{$_}} qw(parsed methods varSyntax);
        die "delta $k" unless $c->{gained}-$c->{lost}==$parts{boundMethods}-$one->{boundMethods}
            && $c->{overlaps}==$one->{overlaps} && $c->{remaining}==sum(map {$_->{overlaps}} @p);
        my %transition=map {$_=>0} @changes;
        my %states;
        for my $s (grep {$_->{issue} eq $k} @sites) {
            my ($a,$b,$n)=@$s{qw(overlay separate n)};
            $states{$_}{$s->{$_}}+=$n for qw(original overlay separate);
            $transition{acquire}+=$n if $a ne 'source' && $b eq 'source';
            $transition{lose}+=$n if $a eq 'source' && $b ne 'source';
            $transition{retarget}+=$n if $s->{binding} eq 'different';
            $transition{overlay_absent}+=$n if $s->{original} eq 'absent' && $a ne 'absent';
        }
        for my $v (qw(original overlay separate)) {
            my $r=$v eq 'original'?$orig:$v eq 'overlay'?$one:\%parts;
            my @fields=qw(siteSource siteOther siteUncertain unvisitedSites);
            die "calls $k" unless sum(@$r{@fields})==$c->{sources};
            for my $state (qw(source other unknown absent)) {
                my $f=shift @fields;
                die "$k $f $v" unless ($states{$v}{$state}//0)==$r->{$f};
            }
        }
        die "balance $k" unless $one->{siteSource}+$transition{acquire}==$parts{siteSource}+$transition{lose};
        my @e=grep {$_->{issue} eq $k} values %$scores;
        die "labels $k" unless @e==$labels->{$k}{gold};
        my ($different,$data,$calls,$gain,$loss)=(0)x5;
        for my $e (@e) {
            my $d=$known->{"$k/$e->{id}"};
            die "depth $k" if grep {$d->{$_}!=$e->{"original_$_"}} qw(deep_bothcall deep_receiver);
            my %diff;
            for my $m (@modes) {
                my ($old,$overlay,$new)=map {$e->{$_."_".$m}} qw(original overlay separate);
                $diff{$m}=1 if $old!=$overlay || $overlay!=$new;
                $diff{gain}=1 if $old<=0 && ($overlay>0 || $new>0);
                $diff{loss}=1 if $old>0 && $new<=0;
            }
            $different++ if keys %diff;
            $data++ if grep {!/bothcall|gain|loss/} keys %diff;
            $calls++ if grep {/bothcall/} keys %diff;
            $gain++ if $diff{gain};
            $loss++ if $diff{loss};
        }
        print join(',',$k,@$one{qw(parsed methods varSyntax sourceInvocations)},@$c{qw(parts gained lost main_gain main_loss overlaps remaining)},
            (map {($one->{$_},$parts{$_})} qw(boundMethods boundAccess unboundAccess siteSource siteUncertain unvisitedSites)),
            @transition{@changes},scalar(@e),$different,$data,$calls,$gain,$loss),"\n";
    }
}
