use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

sub hit { $_[0]>0 && $_[0]<=10 ? 1:0 }
sub route {
    my ($r)=@_;
    return 'prior' if hit($r->{initialized});
    return 'values' if $r->{values_targets};
    return 'receiver' if $r->{receiver_targets};
    return 'deep' if $r->{deep_receiver_targets};
    return 'forward' if $r->{calls_targets};
    return 'reverse' if $r->{backcall_targets};
    return 'mixed' if $r->{bothcall_targets};
    return 'long_call' if $r->{deep_bothcall_targets};
    return 'no_connection';
}
sub run {
    my ($folder)=@_;
    $folder //= 'whole/results';
    my $decisions=index_by("$folder/fourteenth/primary-bounds.csv",'issue');
    my $notes=index_by('fourteenth-reviews.csv','issue');
    my %n=(ninth=>32,tenth=>41,eleventh=>45,twelfth=>26,thirteenth=>9,fourteenth=>79);
    my (%seen,%groups,%project);
    for my $w (sort keys %n) {
        my $new=$w eq 'fourteenth';
        my $count=0;
        for my $r (rows("$folder/$w/all-audit.csv")) {
            next unless $r->{primary};
            my ($k,$repo)=@$r{qw(issue repo)};
            ++$count;
            $project{$repo}//=$w;
            die "$k cohort" if $seen{$k}++ || $project{$repo} ne $w || !$r->{built}
                || !$r->{strict} || !$r->{clean} || !$r->{gold} || $r->{mapped}!=$r->{gold};
            my $p=hit($r->{initialized});
            my $d=$r->{deep_receiver_targets}>0 ? 1:0;
            my $bi=$r->{bothcall_targets};
            die "$k direction" if $r->{calls_targets}>$bi || $r->{backcall_targets}>$bi
                || $bi>$r->{deep_bothcall_targets} || $r->{receiver_targets}>$r->{deep_receiver_targets}
                || $r->{values_targets}>$r->{receiver_targets};
            my @groups=('wave/'.$w,$new ? 'prospective' : 'historical');
            my $eligible=$p || $d;
            my $checked;
            if ($new) {
                my $check=delete $decisions->{$k} or die $k;
                $checked=$check->{checked_hit};
                my $note=delete $notes->{$k} or die $k;
                die "$k decision" unless $check->{initialized_hit}==$p && $check->{reachable_unbounded}==$d
                    && $check->{ceiling_unbounded}==$eligible && $check->{repo} eq $repo
                    && (!$check->{checked_hit} || $eligible);
                push @groups,"family/$note->{hypothesis}","project/$repo";
                push @groups,'prospective/outside' if $r->{outside};
            }
            for my $g (@groups) {
                my $t=$groups{$g}//={};
                ++$t->{reports};
                ++$t->{route($r)};
                ++$t->{flow_ceiling} if $eligible;
                ++$t->{directed_ceiling} if $eligible || $r->{calls_targets} || $r->{backcall_targets};
                ++$t->{all_ceiling} if $eligible || $r->{deep_bothcall_targets};
                ++$t->{hard_kept} if $r->{hard_targets};
                ++$t->{hard_hit} if hit($r->{hard});
                ++$t->{prior_lost} if $p && !$r->{hard_targets};
                ++$t->{checked} if $new && $checked;
                ++$t->{old_empty} unless $r->{retrieved};
            }
        }
        die "$w reports" unless $count==$n{$w};
    }
    die 'unaccounted' if keys %$decisions || keys %$notes;
    my @bins=qw(prior values receiver deep forward reverse mixed long_call no_connection);
    my @fields=(qw(reports required old_empty),@bins,qw(flow_ceiling directed_ceiling all_ceiling hard_kept prior_lost hard_hit checked));
    print join(',','group',@fields),"\n";
    for my $g (sort keys %groups) {
        my $t=$groups{$g};
        my $sum=0;
        for my $f (@bins) {
            $sum+=$t->{$f}//0;
            my %stage=(deep=>'flow_ceiling',reverse=>'directed_ceiling',long_call=>'all_ceiling');
            die "$g $f" if exists($stage{$f}) && $sum!=($t->{$stage{$f}}//0);
        }
        die "$g total" unless $sum==$t->{reports};
        $t->{required}=int((4*$sum+4)/5);
        $t->{checked}='' if $g eq 'historical' || ($g=~m{^wave/} && $g ne 'wave/fourteenth');
        print join(',',$g,map {$t->{$_}//0} @fields),"\n";
    }
}
run(@ARGV) unless caller;
1;
