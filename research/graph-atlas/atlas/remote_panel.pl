use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my %rule=(fifteenth=>'registered',sixteenth=>'registered',seventeenth=>'union',eighteenth=>'isolated');
my @graph=qw(parsed declarations pool unmatched boundMethods syntax unvisitedSites siteUncertain unboundAccess decl_local decl_parameter decl_instance decl_static);
my @stages=qw(gold retrieved declared_targets target_expr mapped values_targets receiver_targets deep_receiver_targets deep_bothcall_targets hard_targets);
my @types=qw(local parameter instance static);
my @counts=(@types,qw(field_free local_or_parameter field_free_calls crossing_flag field_free_simple unresolvedReceiver));
my @columns=(qw(wave issue repo outside),@graph,@stages,@counts,qw(initialized hard policy rank));
print join(',',@columns),"\n";
my (%seen,%projects);
for my $w (qw(fifteenth sixteenth seventeenth eighteenth)) {
    my $base="whole/results/$w";
    my $ranks=index_by($w eq 'fifteenth' ? 'whole/results/transfer/cases.csv' : "$base/evaluation/cases.csv",'issue');
    my $trees=index_by("results/$w-census.csv",'issue');
    my $audits=index_by("$base/all-audit.csv",'issue');
    my $paths=index_by("$base/variable-census/paths.csv",qw(issue view method mode));
    for my $e (sort {$a->{issue} cmp $b->{issue}} rows("$base/eligibility.csv")) {
        my $k=$e->{issue};
        my $s=delete $audits->{$k};
        my $t=delete $trees->{$k};
        die "missing $k" unless $s && $t && $s->{primary}==$e->{primary};
        next unless $e->{primary};
        die "definition $k" unless $e->{strict} && $e->{clean} && !$e->{frame_gold} && $e->{scope} eq 'remote';
        my $rank=delete $ranks->{$k} or die "rank $k";
        die "reuse $k" if $seen{$k}++ || ($projects{$s->{repo}}//=$w) ne $w;
        die "source $k" unless $s->{built} && $s->{parsed}==$t->{regular_java} && $s->{manifest} eq $t->{java_manifest_sha256};
        for my $f (qw(repo gold unique outside mapped initialized pool)) {
            die "$k $f" unless $rank->{$f} eq $s->{$f};
        }
        die "pool $k" unless $s->{pool}==$s->{declarations}+$s->{unmatched} && $s->{mapped}==$s->{gold};
        die "gating $k" unless $s->{hard_targets}<=$s->{receiver_targets}
            && $s->{hard_targets}<=$s->{retrieved} && $s->{receiver_targets}<=$s->{deep_receiver_targets};
        my @p=grep {$_->{issue} eq $k && $_->{view} eq 'all' && $_->{mode} eq 'receiver'} values %$paths;
        die "targets $k" unless @p==$s->{gold};
        my @positive=grep {$_->{steps}>0} @p;
        die "positive $k" unless @positive==$s->{receiver_targets};
        my %c=map {$_=>0} @counts;
        for my $p (@positive) {
            my @nodes=split / \| /,$p->{points};
            my @edges=split / /,$p->{transfers};
            die "distance $k" unless @nodes==@edges+1 && @edges==$p->{steps} && @edges<=24;
            for my $f (@types) {
                my $n=grep {m{/\Q$f\E/[^/]*$}} @nodes;
                die "nodes $k $f" unless $p->{$f}==$n;
                ++$c{$f} if $n;
            }
            my %ops;
            ++$ops{$_} for @edges;
            for my $f (qw(store load argument return unresolvedReceiver)) {
                die "ops $k" unless $p->{$f}==($ops{$f}//0);
            }
            ++$c{unresolvedReceiver} if $p->{unresolvedReceiver};
            next if $p->{instance} || $p->{static};
            die "hidden field $k" if $p->{store} || $p->{load};
            ++$c{field_free};
            ++$c{local_or_parameter} if $p->{local} || $p->{parameter};
            ++$c{field_free_calls} if $p->{argument} || $p->{return};
            my $entered=0;
            my $flag=0;
            for (@edges) {
                $entered=1 if $_ eq 'argument';
                $flag=1 if $entered && $_ eq 'return';
            }
            ++$c{$flag ? 'crossing_flag' : 'field_free_simple'};
        }
        my %out=(%$s,%c,wave=>$w,policy=>$rule{$w},rank=>$rank->{$rule{$w}});
        print join(',',@out{@columns}),"\n";
    }
    die "extras $w" if keys %$ranks || keys %$trees || keys %$audits;
}
