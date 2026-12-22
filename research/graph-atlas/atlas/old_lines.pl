use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use Digest::SHA qw(sha256_hex);
my $d=shift or die 'expected diff cache';
my $labels=index_by('results/changes-dev.csv','issue');
my %paths=map {join('/',@$_{qw(issue method_id)})=>$_} grep {
    $_->{mode} eq 'receiver' && $_->{status} eq 'reached' &&
    $_->{compatible} && $_->{assessed} && $_->{first_old}
} rows('results/first-exit.csv');
my $w='whole/results/original-witness';
my (%first,%last,%patches);
for my $s (rows("$w/steps.csv.gz")) {
    my $k=join '/',@$s{qw(issue method_id)};
    next unless $paths{$k} && $s->{mode} eq 'receiver' && $s->{rule} eq 'shortest';
    if (!$s->{step}) {
        die "start $k" if $first{$k} || $s->{owner}!=$s->{method_id};
        $first{$k}=$s;
    }
    if ($s->{root}) {
        die "end $k" if $last{$k} || $s->{step}!=$paths{$k}{steps};
        $last{$k}=$s;
    }
}
sub patch {
    my ($k)=@_;
    open my $h,'<:raw',"$d/$k.diff" or die "$k $!";
    my $hash=Digest::SHA->new(256);
    my ($file,$lo,$hi,$n,$m,$chunk,%entries);
    while (my $line=<$h>) {
        $hash->add($line);
        chomp $line;
        if ($line=~/^diff --git /) {
            die "partial $k" if $n || $m;
            undef $file;
        } elsif ($line=~/^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/) {
            die "partial $k" if $n || $m;
            ($lo,$n,$hi,$m)=($1,$2//1,$3,$4//1);
            $chunk={};
        } elsif ($n || $m) {
            next if $line=~/^\\ /;
            if ($n && $line=~s/^-//) {
                $entries{$file}{$lo}=[$line,$chunk] if defined $file;
                $lo++;
                $n--;
            } elsif ($m && $line=~s/^\+//) {
                if (defined $file) {
                    $entries{$file}{all}{$hi}=$line;
                }
                $chunk->{$hi++}=$line;
                $m--;
            } else { die "body $k" }
        } elsif ($line=~m{^--- a/(.+\.java)$}) { $file=$1 }
    }
    close $h or die $!;
    die "hash $k" if $n || $m || $hash->hexdigest ne $labels->{$k}{patch_sha256};
    return \%entries;
}
sub trim {
    my $s=shift;
    $s=~s/^[\t ]+|[\t \r]+$//g;
    return $s;
}
die 'keys' unless keys(%paths)==58 && keys(%first)==58 && keys(%last)==58;
print join(',',qw(issue method_id strict channel op line old_sha256 exact_same_hunk trimmed_same_hunk identifier_carried exact_file trimmed_file log_sink frame_line unbound control receiver unresolved end_op end_line)),"\n";
for my $key (sort keys %paths) {
    my ($x,$s,$e)=($paths{$key},$first{$key},$last{$key});
    my $k=$x->{issue};
    my $patch=($patches{$k}//=patch($k));
    my ($line,$new)=@{$patch->{$s->{file}}{$s->{line}} or die "old $key"};
    my $name=$s->{name};
    my $named=$s->{op}=~/^(read|write|call|local)$/ && $name=~/^[a-zA-Z_\$][a-zA-Z_\$0-9]*$/;
    my $has=qr/(?<![a-zA-Z_\$0-9])\Q$name\E(?![a-zA-Z_\$0-9])/;
    my @at=sort {$a<=>$b} keys %$new;
    my $match=join(' ',grep {$new->{$_} eq $line} @at);
    my $same=join(' ',grep {trim($new->{$_}) eq trim($line)} @at);
    my $carried=$named && $line=~$has ? 0+(grep {$new->{$_}=~$has} @at) : '';
    my $all=$patch->{$s->{file}}{all}//{};
    my @lines=sort {$a<=>$b} keys %$all;
    my $file_match=join(' ',grep {$all->{$_} eq $line} @lines);
    my $file_same=join(' ',grep {trim($all->{$_}) eq trim($line)} @lines);
    print join(',',@$x{qw(issue method_id strict channel)},@$s{qw(op line)},sha256_hex($line),$match,$same,$carried,$file_match,$file_same,
        @$x{qw(log_sink frame_line unbound control receiver unresolved)},@$e{qw(op line)}),"\n";
}
die "reports" unless keys(%patches)==29;
