package Choose63;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
use List::Util qw(max sum);
our @EXPORT_OK=qw(family kind choose hit arms);
sub family {
    my ($repo)=@_;
    return $1 if $repo =~ /^(maven|commons|directory|myfaces|nifi|servicemix)\d*-/;
    return 'httpcomponents' if $repo =~ /^(httpasyncclient|httpcomponents-client)$/;
    return $repo;
}
sub kind {
    my ($logs,$frames)=@_;
    die 'root counts' unless "$logs $frames" =~ /^\d+ \d+$/;
    return $logs ? ($frames ? 'both' : 'logs') : ($frames ? 'frames' : 'neither');
}
sub arms {
    return qw(distant distant_data8 distant_data5 distant_data0 registered registered_data8 registered_data5 registered_data0);
}
sub hit {return 0+($_[0]>0 && $_[0]<=10)}
sub choose {
    my ($training,$omit,$kind)=@_;
    my @fit=grep {$_->{family} ne $omit && ($kind eq 'all' || $_->{kind} eq $kind)} @$training;
    my ($arm,$best)=('distant',0);
    my %families=map {$_->{family}=>1} @fit;
    for my $a (arms()) {
        my %net;
        for my $r (@fit) {
            $net{$r->{family}}+=hit($r->{$a})-hit($r->{distant});
        }
        my $floor=(sum(values %net)//0)-max(0,values %net);
        ($arm,$best)=($a,$floor) if $floor>$best;
    }
    return ($arm,$best,scalar @fit,scalar keys %families);
}
1;
