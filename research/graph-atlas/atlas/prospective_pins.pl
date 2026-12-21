use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
use ApacheFields qw(load_json);

my ($manifest,$peer,$book)=@ARGV;
die "expected pin file, catalogue and casebook\n" unless @ARGV==3;
open my $prior,'-|',$^X,"$FindBin::Bin/check_pins.pl",@ARGV or die $!;
my @pins=<$prior>;
close $prior or die 'prior screening failed';
my $last=load_json('seventeenth.json');
my (%prefix,%repo,%sha,%seen);
for my $k (keys %$last) {
    my ($p,$rev)=@{$last->{$k}};
    $prefix{$k}=$repo{lc $p}=$sha{$rev}=1;
}
for my $r (rows('results/seventeenth-pairs.csv')) {
    my ($k)=$r->{issue}=~/^([A-Z0-9]+)-\d+$/;
    die $r->{issue} unless $prefix{$k} && $last->{$k}[0] eq $r->{repo} && !$seen{$r->{issue}}++;
    $sha{$_}=1 for @$r{qw(parent fix)};
}
die 'incomplete history' unless keys(%seen)==81;
for my $line (@pins) {
    my ($k,$p,$rev)=split ' ',$line;
    die "seventeenth overlap $k $p\n" if $prefix{$k} || $repo{lc $p} || $sha{$rev};
}
print @pins;
