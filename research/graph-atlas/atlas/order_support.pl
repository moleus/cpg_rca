use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my @metrics=qw(reports lines distinct multi dates offsets thread repeated_explicit repeated_uuid dated_uuid timed_explicit timed_uuid either_timed);
push @metrics,qw(drill drill_within_role drill_cross_role_or_fragment drill_cross_query drill_mixed);
my $drill=index_by('results/drill-threads.csv','issue');
my (%counts,%seen);
for my $w (qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth)) {
    my $prefix=$w eq 'ninth'?'project':$w;
    my ($logs,$opaque)=map {index_by("results/$prefix-$_.csv",'issue')} qw(observations opaque);
    for my $r (rows("whole/results/$w/all-audit.csv")) {
        my $k=$r->{issue};
        die "repeated $k" if $seen{$k}++;
        my ($l,$u)=map {delete $_->{$k} or die "missing $k"} ($logs,$opaque);
        for my $x ($l,$u) {
            die "identity $k" if $x->{repo} ne $r->{repo} || $x->{dataset} ne $w;
            die "id $k" if $x->{timed_ids}>$x->{repeated_ids};
        }
        die "counts $k" if $l->{lines}<$l->{distinct_lines} || $l->{distinct_lines}<$l->{full_dates}
            || $l->{full_dates}<$l->{offset_dates} || $u->{dated_ids}<$u->{timed_ids}
            || $u->{usable}+$u->{ambiguous}!=$u->{with_uuid};
        my @n=(1,$l->{lines},$l->{distinct_lines},$l->{distinct_lines}>=2,$l->{full_dates}>=2,
            $l->{offset_dates}>=2,$l->{bracket_threads}>0 || $l->{repeated_threads}>0,
            $l->{repeated_ids}>0,$u->{repeated_ids}>0,$u->{dated_ids}>0,
            $l->{timed_ids}>0,$u->{timed_ids}>0,$l->{timed_ids}>0 || $u->{timed_ids}>0);
        if ($r->{repo} eq 'drill') {
            my $t=delete $drill->{$k} or die "missing Drill $k";
            my $within=$t->{same_foreman}+$t->{same_fragment};
            my $cross=$t->{across_roles}+$t->{across_fragments};
            my $other=$t->{across_queries};
            die "pairs $k" if 2*($within+$cross+$other)!=$t->{tags}*($t->{tags}-1);
            push @n,1,$within>0,$cross>0,$other>0,($within>0 && $cross+$other>0);
        } else {
            push @n,(0)x5;
        }
        my @group=('all');
        if ($r->{primary}) {
            push @group,'primary';
            push @group,'outside' if $r->{outside};
            push @group,'unreachable_miss' if !$r->{deep_receiver_targets} && (!$r->{initialized} || $r->{initialized}>10);
        }
        for my $label (@group) {
            for my $scope ($w,'pooled') {
                my $a=$counts{"$scope,$label"}//=[(0)x@metrics];
                $a->[$_]+=$n[$_] for 0..$#metrics;
            }
        }
        print STDERR "$k $r->{repo} $l->{repeated_ids} $u->{repeated_ids} $u->{dated_ids}\n"
            if @ARGV && $r->{primary} && ($u->{repeated_ids} || $l->{repeated_ids});
    }
    die "extras $w" if grep {$_->{dataset} eq $w} (values %$logs,values %$opaque);
}
die "extra Drill" if keys %$drill;
my $bounds=index_by("results/path-ceiling.csv",qw(wave group base));
print join(',',qw(wave group),@metrics),"\n";
for my $key (sort keys %counts) {
    my ($w,$g)=split ',',$key;
    my ($group,$field)=$g eq 'unreachable_miss'?('primary','no_deep_miss'):($g,'reports');
    die "$key counts" unless $bounds->{"$w/$group/initialized"}{$field}==$counts{$key}[0];
    print join(',',$key,@{$counts{$key}}),"\n";
}
