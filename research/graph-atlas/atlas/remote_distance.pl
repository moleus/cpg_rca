use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use List::Util qw(min);
use AtlasTables qw(rows index_by);

my $by_case=@ARGV==1 && $ARGV[0] eq 'cases';
die 'expected no arguments or cases' if @ARGV && !$by_case;
my $dir='whole/results/full-roots';
my $all=index_by("$dir/cases.csv",'issue');
my $prior=index_by('results/original-path-cases.csv','issue');
my $tags=index_by('results/original-strict.csv','issue');
my %frames=map {$_->{issue}=>$_} grep {$_->{wave} eq 'original'} rows('results/wrapped.csv');
my $labels=index_by("$dir/targets.csv",qw(issue method));
die 'cohort' unless keys(%$all)==271 && keys(%$prior)==271 && keys(%frames)==271 && keys(%$labels)==972;
my %edits;
push @{$edits{$_->{issue}}},$_ for values %$labels;
my %groups;
my @flags=qw(reports edits retrieved all_retrieved prior values receiver deep_values deep_receiver by_call disconnected
    both_prior_path only_prior only_path neither ceiling value_hit receiver_hit call_hit);
if ($by_case) {print join(',',qw(issue repo tag strict frame_method frame_stem role nearest band distant),@flags),"\n"}
for my $q (sort keys %$all) {
    my $c=$all->{$q};
    my $p=$prior->{$q};
    my $f=$frames{$q};
    my @t=@{$edits{$q}};
    my $strict=$p->{strict};
    my $w=$tags->{$q};
    die $q unless @t==$c->{gold} && $f->{gold}==@t && $p->{gold}==@t && $strict==$c->{strict}
        && $strict==$f->{primary} && $strict==!!$w;
    my $frame=0+!!($f->{method} || $f->{fixed_method});
    my $file=0+!!($f->{stem} || $f->{fixed_stem});
    my $direct=grep {$_->{role}} @t;
    die "$q direct" unless $direct==$c->{root_targets} && $c->{trace_strict}==($strict && !$frame);
    my @off=grep {!$_->{role}} @t;
    my %best;
    for my $mode (qw(values receiver deep_values deep_receiver deep_bothcall)) {
        my @d=grep {$_>0} map {$_->{$mode}} @off;
        $best{$mode}=@d ? min(@d) : -1;
        die "$q $mode" unless @d==$c->{"${mode}_targets"} && $best{$mode}==$c->{"${mode}_best"};
    }
    my $near=$direct ? 0 : $best{deep_bothcall};
    my $band=$near==-1 ? 'unconnected' : $near==0 ? 'direct' : $near==1 ? 'adjacent' : $near==2 ? 'two' : 'three_plus';
    my $start=$p->{prior};
    my $reach=$best{deep_receiver}>0;
    my %m=(reports=>1,edits=>scalar @t,prior=>$start,by_call=>($best{deep_bothcall}>0),disconnected=>($near<0),
        both_prior_path=>($start && $reach), only_prior=>($start && !$reach), only_path=>(!$start && $reach),
        neither=>(!$start && !$reach),ceiling=>($start || $reach));
    for my $mode (qw(values receiver deep_values deep_receiver)) {
        $m{$mode}=$best{$mode}>0;
    }
    for my $pair ([value_hit=>'deep_values'],[receiver_hit=>'deep_receiver'],[call_hit=>'deep_bothcall']) {
        my ($flag,$mode)=@$pair;
        my $rank=$c->{"${mode}_through"};
        $m{$flag}=$best{$mode}>0 && $rank>0 && $rank<=10;
    }
    my @groups;
    if ($strict) {
        die "$q prior" unless $w->{producers}==$start && $w->{gold}==@t;
        $m{retrieved}=$w->{retrieved};
        $m{all_retrieved}=$w->{complete_pool};
        push @groups,'01_frozen';
        push @groups,'02_no_frame_method' if !$frame;
        push @groups,'03_no_direct' if !$frame && !$direct;
        if (!$frame && !$direct && $near!=1) {
            push @groups,'04_nonadjacent';
            push @groups,'05_outside_frame_file' unless $file;
            if (!$file && $near!=2) {
                push @groups,'06_distant';
                push @groups,"tag/$w->{mechanism}","repo/$c->{repo}";
            }
        }
        push @groups,"band/$band";
    }
    if ($by_case) {
        print join(',',$q,$c->{repo},$w ? $w->{mechanism} : '',$strict,$frame,$file,$direct,$near,$band,0+!!(grep {$_ eq '06_distant'} @groups),
            map {defined $m{$_} ? 0+$m{$_} : ''} @flags),"\n";
    }
    for my $g (@groups) {
        $groups{$g}{$_}+=0+$m{$_} for @flags;
    }
}
exit if $by_case;
print join(',',qw(group need),@flags),"\n";
for my $g (sort keys %groups) {
    my $s=$groups{$g};
    my $need=0;
    ++$need while 5*$need<4*$s->{reports};
    die $g unless $s->{reports}==$s->{ceiling}+$s->{neither};
    print join(',',$g,$need,@$s{@flags}),"\n";
}
