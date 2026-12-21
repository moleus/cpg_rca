use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my (%obs,%counts,%input);
for my $r (rows('results/exception-headers.csv')) {
    my ($w,$q,$role,$type,$d,$n)=@$r{qw(wave issue role type message_sha256 count)};
    die "wave $q" unless ($input{$q}//=$w) eq $w;
    my $seen=$obs{$q}//={};
    if (!$n) {
        die "empty $q" if length($role.$type.$d) || keys %$seen;
        $seen->{empty}=1;
        next;
    }
    die "signature $q" if $seen->{empty} || $d!~/^[a-f0-9]{64}$/ || !length($type) ||
        $role!~/^(cause|bare|thread|suppressed)$/ || $n!~/^[1-9]\d*$/;
    die "duplicate $q" if $seen->{join(' ',$role,$type,$d)}++;
    $seen->{any}=1;
    $seen->{active}=1 unless $role eq 'suppressed';
    $seen->{cause}=1 if $role eq 'cause';
}
my @columns=qw(reports any active cause prior graph_or_prior active_new cause_new active_ceiling cause_ceiling);
for my $w (qw(original ninth tenth eleventh twelfth thirteenth fourteenth)) {
    my $old=$w eq 'original';
    my $file=$old ? 'results/original-pairs.csv' : "whole/results/$w/all-audit.csv";
    for my $r (rows($file)) {
        my $q=$r->{issue};
        die "wave $q" unless delete($input{$q}) eq $w;
        my $h=delete $obs{$q};
        my @groups=($w);
        my $strict=$r->{$old?'strict':'primary'};
        push @groups,"$w.strict" if $strict;
        push @groups,'historical.strict' if $strict && !$old && $w ne 'fourteenth';
        for my $g (@groups) {
            my $c=$counts{$g}//={};
            $c->{reports}++;
            $c->{$_}+=!!$h->{$_} for qw(any active cause);
            next if $old;
            my $p=$r->{initialized}>0 && $r->{initialized}<=10;
            my $bound=$p || $r->{deep_receiver_targets}>0;
            $c->{prior}+=$p;
            $c->{graph_or_prior}+=$bound;
            for my $s (qw(active cause)) {
                $c->{$s.'_new'}+=!$bound && !!$h->{$s};
                $c->{$s.'_ceiling'}+=$bound || !!$h->{$s};
            }
        }
    }
}
die 'coverage' if keys %input || keys %obs;
my $limits=index_by('results/reach-bounds.csv','group');
for my $g (qw(historical fourteenth)) {
    my $c=$counts{"$g.strict"};
    my $ref=$limits->{$g eq "fourteenth" ? "prospective" : $g} or die $g;
    die $g unless $c->{reports}==$ref->{reports} && $c->{prior}==$ref->{prior}
        && $c->{graph_or_prior}==$ref->{flow_ceiling};
}
print join(',', 'group', @columns),"\n";
for my $g (sort keys %counts) {
    my $c=$counts{$g};
    print join(',', $g, map { $c->{$_}//'' } @columns),"\n";
}
