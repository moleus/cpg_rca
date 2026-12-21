use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
use WrappedFrames qw(body framed repaired);
use JSON::PP;
use Digest::SHA qw(sha256_hex);
use Encode qw(encode_utf8);
use Time::HiRes qw(usleep);

sub adjacent {
    my ($raw)=@_;
    my ($text,$steps)=repaired(body($raw));
    my %joined;
    for my $s (@$steps) { $joined{$_}=1 for ($s->[0]+1)..$s->[1] }
    my ($prev,@entries);
    my @lines=split /\n/,$text;
    for my $i (0..$#lines) {
        next if $joined{$i};
        my @points=$lines[$i]=~/^\s*at\s+/ ? framed($lines[$i]) : ();
        if (@points!=1) { undef $prev; next }
        my ($stem,$name,$line)=@{$points[0]};
        if (defined $prev && length($prev) && length($name) && length($stem) && $line>0 && $line<2**31) {
            push @entries,[$stem,$name,int($line),$prev];
        }
        $prev=$lines[$i]=~/\.<init>\s*\(/ ? '<init>' : $name;
    }
    return @entries;
}
sub run {
    my ($root)=@_;
    die 'expected original cache' unless $root;
    my %want=map {$_->{issue}=>$_->{desc_sha256}} grep {$_->{wave} eq 'original'} rows('results/wrapped.csv');
    my %allowed=map {join("\t",@{$_}{qw(issue stem method line)})=>1} rows('results/stack-original.tsv');
    die 'intake' unless keys(%want)==271;
    my (%seen,%out);
    for my $file (sort glob("$root/jira-all-*.json")) {
        open my $h,'-|','jq','-c','--argjson','ids',encode_json(\%want),
            '.issues[]|select($ids[.key])|[.key,.fields.description]',$file or die $!;
        while (<$h>) {
            my ($q,$text)=@{decode_json($_)};
            $text//='';
            die $q if $seen{$q}++ || sha256_hex(encode_utf8($text)) ne $want{$q};
            for my $v (adjacent($text)) {
                my $key=join("\t",$q,@$v[0..2]);
                die "unregistered frame $q" unless $allowed{$key};
                $out{"$key\t$v->[3]"}++;
            }
        }
        close $h or die $!;
        usleep 80000;
    }
    die 'incomplete' unless keys(%seen)==271;
    print "issue\tstem\tmethod\tline\tcallee\tcount\n";
    for my $key (sort keys %out) { print "$key\t$out{$key}\n" }
}
run(@ARGV) unless caller;
1;
