use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my $archive=index_by('results/archive-cases.csv',qw(wave issue));
my $latest=@ARGV && $ARGV[0] eq '--seventeenth';
die 'unexpected argument' if @ARGV && (!$latest || @ARGV>1);
my %totals;
my @flags=qw(reports frame_stem log_stem header_stem prior deep both only_prior only_path neither ceiling);
for my $r (rows($latest ? 'results/seventeenth-types.csv' : 'results/explicit-types.csv')) {
    next unless $r->{primary};
    my ($w,$q)=@$r{qw(wave issue)};
    my @g=($w);
    if ($latest) {
        die $q unless $w eq 'seventeenth';
    } elsif ($w eq 'original') {
        push @g,'distant' if $r->{distant};
    } else {
        my $a=$archive->{"$w/$q"};
        die $q unless $a->{primary} && $a->{reachable}==$r->{deep} && ($a->{prior}>0 && $a->{prior}<=10)==$r->{prior};
        push @g,'later';
        push @g,'archive_disjoint' unless $a->{any};
    }
    die "$q visibility" if $r->{unmentioned}==!!($r->{frame_stem} || $r->{log_stem} || $r->{header_stem});
    my ($p,$d)=@$r{qw(prior deep)};
    for my $g (@g) {
        for my $slice ('all',($r->{unmentioned} ? 'unmentioned' : 'visible')) {
            my $t=$totals{"$g,$slice"} //= {};
            ++$t->{reports};
            $t->{$_}+=$r->{$_} for qw(frame_stem log_stem header_stem prior deep);
            $t->{both}+=($p && $d);
            $t->{only_prior}+=($p && !$d);
            $t->{only_path}+=(!$p && $d);
            $t->{neither}+=(!$p && !$d);
            $t->{ceiling}+=($p || $d);
        }
    }
}
print join(',',qw(group subset need),@flags),"\n";
for my $key (sort keys %totals) {
    my $t=$totals{$key};
    my $need=0;
    ++$need while 5*$need<4*$t->{reports};
    die $key unless $t->{reports}==$t->{ceiling}+$t->{neither};
    print join(',',$key,$need,@$t{@flags}),"\n";
}
