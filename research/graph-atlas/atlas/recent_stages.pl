use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum);

my $wave=shift // '';
die "expected intake 13 through 18" unless $wave =~ /^(thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|eighteenth)$/;
my $root="whole/results/$wave";
my $tree=index_by("results/$wave-census.csv",'issue');
my $eligible=index_by("$root/eligibility.csv",'issue');
my $roots=index_by("$root/root-counts.csv",'issue');
my $prior=index_by("$root/prior-audit.csv",'issue');
my $graphs=index_by("$root/graphs.csv",qw(issue view));
my $vars=index_by("$root/variable-census/cases.csv",qw(issue view));
my $paths=index_by("$root/variable-census/paths.csv",qw(issue view method mode));
my $targets=index_by("$root/targets.tsv.gz",qw(issue method));
my %labels;
push @{$labels{$_->{issue}}},$_->{method} for values %$targets;
my @types=qw(local parameter instance static);
my @pop=qw(intake primary unique outside initialized_miss both logger_only stack_only neither);
my @stats=qw(parsed syntax declarations boundMethods sourceInvocations siteSource siteOther siteUncertain unvisitedSites boundAccess unboundAccess gold retrieved target_file declared_targets target_expr mapped prior added unmatched pool values_targets receiver_targets deep_values_targets deep_receiver_targets hard_targets);
my @steps=qw(retrieved declared_targets target_expr mapped values_targets receiver_targets deep_values_targets deep_receiver_targets hard_targets);
my @effects=qw(gained shorter lost longer unchanged);
my @tags=(@types,qw(use store argument return unresolvedReceiver field_pair local_use parameter_use write_use variable_without_static paired unpaired_variable_without_static));
my %out;
sub verify_path {
    my ($p)=@_;
    my @edges=split / /,$p->{transfers};
    my @points=split / \| /,$p->{points};
    my $d=$p->{steps};
    die 'path length' unless $d==-1 ? (!@edges && !@points) : ($d>0 && $d<=24 && @points==$d+1 && @edges==$d);
    my (%ids,%freq,@ops);
    for (@points) {
        die "path point $_" unless m{^(\d+)@.*/([^/]+)/[^/]*$} && !$ids{$1}++;
        push @ops,$2;
        ++$freq{$2};
    }
    for my $k (@types) { die $k unless $p->{$k}==($freq{$k}//0) }
    my (%count,$entered);
    for my $i (0..$#edges) {
        my $e=$edges[$i];
        ++$count{$e};
        $entered=0 if $e eq 'store' || $e eq 'load';
        $entered=1 if $e eq 'argument';
        $count{paired}=1 if $e eq 'return' && $entered;
        if ($e eq 'store') {
            die 'field' unless $ops[$i] eq 'write' && $ops[$i+1]=~/^(instance|static)$/
                && $edges[$i+1] eq 'load' && $ops[$i+2] eq 'read';
            ++$count{field_pair};
        }
        if ($e eq 'use') {
            die 'use' unless $ops[$i]=~/^(local|parameter|write)$/ && $ops[$i+1] eq 'read';
            ++$count{$ops[$i].'_use'};
        }
    }
    for my $k (qw(use store load argument return receiver unresolvedReceiver)) {
        die $k unless ($count{$k}//0)==$p->{$k};
    }
    die 'unpaired field' unless $p->{load}==$p->{store};
    $count{variable_without_static}=!$p->{static} && ($p->{use} || $p->{store});
    $count{unpaired_variable_without_static}=$count{variable_without_static} && !$count{paired};
    $count{$_}=$freq{$_}//0 for @types;
    return map {0+!!$count{$_}} @tags;
}
for my $a (rows("$root/all-audit.csv")) {
    my $k=$a->{issue};
    my $e=delete $eligible->{$k};
    my $obs=delete $roots->{$k};
    my $t=delete $tree->{$k};
    my $p=delete $prior->{$k};
    my $methods=delete($labels{$k})//[];
    die "$k roots" unless $obs && $obs->{parent} eq $t->{parent} && $obs->{repo} eq $a->{repo};
    die "$k inventory" unless $p && $e && $t && $e->{repo} eq $t->{repo} && $e->{repo} eq $a->{repo}
        && $a->{gold}==@$methods && $a->{parsed}==$t->{regular_java} && !$t->{nonregular_java}
        && $a->{manifest} eq $t->{java_manifest_sha256} && $a->{pool}==$a->{declarations}+$a->{unmatched}
        && $a->{pool}==$a->{prior}+$a->{added} && $a->{boundMethods}<=$a->{declarations}
        && $a->{sourceInvocations}==sum(@$a{qw(siteSource siteOther siteUncertain unvisitedSites)});
    my $v;
    for my $view (qw(prior all)) {
        my $g=delete $graphs->{"$k/$view"};
        my $c=delete $vars->{"$k/$view"};
        my $r=$view eq 'all' ? $a : $p;
        die "$k $view graph" unless $g && $c && $r->{built} && $g->{methods}==$a->{declarations}
            && $g->{parent} eq $t->{parent} && $g->{tree} eq $t->{tree} && $c->{primary}==$e->{primary};
        for my $f (qw(primary repo gold retrieved unique outside)) {
            die "$k eligibility $f" unless $e->{$f} eq $r->{$f};
        }
        for my $f (qw(digest manifest parsed boundMethods sourceInvocations siteSource siteOther siteUncertain unvisitedSites boundAccess unboundAccess)) {
            die "$k graph $f" unless $g->{$f} eq $a->{$f} && $r->{$f} eq $a->{$f};
        }
        for my $f (grep {/^var/} keys %$c) {
            die "$k $f" unless $c->{$f}==($g->{$f}//0) && (!$v || $c->{$f}==$v->{$f});
        }
        $v=$c;
    }
    die "$k variables" unless !$v->{varRepeatedSyntax} && $v->{varSyntax}==sum(@$v{qw(var_local_syntax var_parameter_syntax var_field_syntax)});
    my %s=(reports=>1,map {$_=>$a->{$_}} @stats);
    $s{$_}=0+!!$a->{$_} for qw(logMethods frameMethods anchors frameCalls logs);
    for my $group (qw(local parameter field)) {
        my $prefix="var_".$group.'_';
        die "$k $group" unless $v->{$prefix.'syntax'}==sum(map {$v->{$prefix.$_}} qw(mapped unbound ambiguous missing));
    }
    for my $kind (@types) {
        die "$k $kind" unless $v->{"varMapped_$kind"}+$v->{"varExtra_$kind"}==$a->{"decl_$kind"};
    }
    die "$k mapped" unless sum(@$v{qw(var_local_mapped var_parameter_mapped var_field_mapped)})==
        sum(map {$v->{"varMapped_$_"}} @types,'other');
    die "$k access" unless $a->{boundAccess}==sum(map {$v->{$_}} grep {/^varAccess_/} keys %$v)
        && $v->{varUnbound_read}+$v->{varUnbound_write}==$a->{unboundAccess};
    $s{$_}=$v->{$_} for grep {/^var/} keys %$v;
    $s{"any_$_"}=0+!!$s{$_} for @steps;
    $s{"hit_$_"}=0+($a->{$_}>0 && $a->{$_}<=10) for qw(initialized hard supplied);
    for my $mode (qw(values receiver)) {
        my %d=map {$_=>0} (@effects,@tags,qw(before after mapped_matches));
        for my $m (@$methods) {
            my $before=delete $paths->{"$k/prior/$m/$mode"};
            my $after=delete $paths->{"$k/all/$m/$mode"};
            for ($before,$after) {
                die "$k $mode $m" unless $_ && $_->{primary}==$a->{primary};
            }
            verify_path($before);
            my @ind=verify_path($after);
            $d{$tags[$_]}+=$ind[$_] for 0..$#tags;
            my ($b,$f)=($before->{steps},$after->{steps});
            $d{before}+=($b>0);
            $d{after}+=($f>0);
            ++$d{$b==$f?'unchanged':$b<0?'gained':$f<0?'lost':$b>$f?'shorter':'longer'};
            $d{mapped_matches}+=($after->{matches}==1);
            die "$k $mode identity" unless $after->{matches}==$before->{matches};
        }
        die "$k $mode target" unless $d{before}==$p->{$mode.'_targets'} && $d{after}==$a->{$mode.'_targets'}
            && $d{mapped_matches}==$a->{declared_targets};
        for my $tag (keys %d) {
            $s{$mode.'_'.$tag}=$d{$tag};
            $s{'any_'.$mode.'_'.$tag}=0+!!$d{$tag};
        }
    }
    my @selected=('intake');
    push @selected,$obs->{logger} ? ($obs->{stack} ? 'both' : 'logger_only') :
        ($obs->{stack} ? 'stack_only' : 'neither');
    if ($a->{primary}) {
        push @selected,'primary';
        push @selected,'unique' if $a->{unique};
        push @selected,'outside' if $a->{outside};
        push @selected,'initialized_miss' unless $s{hit_initialized};
    }
    for my $key (keys %s) {
        $out{$key}{$_}+=$s{$key} for @selected;
    }
}
die 'orphan' if keys(%labels) || grep {keys %$_} ($paths,$graphs,$vars,$prior,$tree,$eligible,$roots);
print join(',',qw(wave measure),@pop),"\n";
for my $key (sort keys %out) {
    die "$key observation partition" unless $out{$key}{intake}==sum(map {$out{$key}{$_}//0} @pop[5..8]);
    print join(',',$wave,$key,map {$out{$key}{$_}//0} @pop),"\n";
}
