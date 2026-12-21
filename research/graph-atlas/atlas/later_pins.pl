use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
use ApacheFields qw(load_json);
use Cohort ();

my ($manifest,$peer,$book,@waves)=@ARGV;
die "expected pins, two peer files and completed intakes" unless @waves;
open my $h,'-|',$^X,"$FindBin::Bin/prospective_pins.pl",$manifest,$peer,$book or die $!;
my @pins=<$h>;
close $h or die 'initial screen';
my (%projects,%tips,%cases);
for my $w (@waves) {
    die "invalid intake" unless $w=~/^[a-z]+$/;
    my $n=Cohort::size($w,"$w.json",'results');
    my $prior=load_json("$w.json");
    for my $k (keys %$prior) {
        my ($p,$rev)=@{$prior->{$k}};
        die "$k repeated history" if $projects{$k}++ || $projects{lc $p}++ || $tips{$rev}++;
    }
    for my $r (rows("results/$w-pairs.csv")) {
        die "$r->{issue} repeated history" if $cases{$r->{issue}}++;
        --$n;
        $tips{$_}=1 for @$r{qw(parent fix)};
    }
    die "$w coverage" if $n;
}
for my $line (@pins) {
    my ($k,$p,$rev)=split ' ',$line;
    die "later overlap $k $p\n" if $projects{$k} || $projects{lc $p} || $tips{$rev};
}
print @pins;
